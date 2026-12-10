"""Optional integration with the Koha integrated library system.

Seedshelf can check library cards against Koha's REST API
(``GET /api/v1/patrons?cardnumber=…``) so only valid, unexpired cards borrow
seed, and it can export the catalog as MARCXML for import into Koha.

Authentication uses OAuth2 client credentials (``KOHA_CLIENT_ID`` and
``KOHA_CLIENT_SECRET``) or HTTP basic auth (``KOHA_USERNAME`` and
``KOHA_PASSWORD``). Enable the matching option under Koha's
*Administration > System preferences > Web services*.
"""

from __future__ import annotations

import base64
import datetime as dt
import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

from django.conf import settings

logger = logging.getLogger(__name__)


class KohaError(Exception):
    """Koha answered, but not in a way we can use."""


class KohaUnavailable(KohaError):
    """Koha could not be reached (network error, timeout or server error)."""


@dataclass(frozen=True)
class KohaPatron:
    patron_id: str
    cardnumber: str
    firstname: str
    surname: str
    email: str
    expiry_date: dt.date | None
    restricted: bool

    @property
    def is_expired(self) -> bool:
        return self.expiry_date is not None and self.expiry_date < dt.date.today()

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> KohaPatron:
        expiry = data.get("expiry_date")
        try:
            expiry_date = dt.date.fromisoformat(expiry) if expiry else None
        except ValueError:
            expiry_date = None
        return cls(
            patron_id=str(data.get("patron_id", "")),
            cardnumber=str(data.get("cardnumber") or ""),
            firstname=str(data.get("firstname") or ""),
            surname=str(data.get("surname") or ""),
            email=str(data.get("email") or ""),
            expiry_date=expiry_date,
            restricted=bool(data.get("restricted", False)),
        )


class KohaClient:
    def __init__(
        self,
        base_url: str,
        *,
        client_id: str = "",
        client_secret: str = "",
        username: str = "",
        password: str = "",
        timeout: float = 5.0,
    ) -> None:
        if urllib.parse.urlsplit(base_url).scheme not in {"http", "https"}:
            raise ValueError("The Koha API URL must start with http:// or https://")
        self.base_url = base_url.rstrip("/")
        self.client_id = client_id
        self.client_secret = client_secret
        self.username = username
        self.password = password
        self.timeout = timeout
        self._token: str | None = None
        self._token_expires_at = 0.0

    # -- transport --------------------------------------------------------

    def _open(self, request: urllib.request.Request) -> Any:
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:  # noqa: S310 (scheme checked in __init__)
                body = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            if exc.code >= 500:
                raise KohaUnavailable(f"Koha returned HTTP {exc.code}") from exc
            raise KohaError(f"Koha returned HTTP {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise KohaUnavailable(f"Could not reach Koha: {exc}") from exc
        try:
            return json.loads(body) if body else None
        except json.JSONDecodeError as exc:
            raise KohaError("Koha returned a response that is not JSON") from exc

    def _auth_header(self) -> str | None:
        if self.client_id and self.client_secret:
            return f"Bearer {self._access_token()}"
        if self.username and self.password:
            raw = f"{self.username}:{self.password}".encode()
            return f"Basic {base64.b64encode(raw).decode()}"
        return None

    def _access_token(self) -> str:
        if self._token and time.monotonic() < self._token_expires_at:
            return self._token
        payload = urllib.parse.urlencode(
            {
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
            }
        ).encode()
        request = urllib.request.Request(  # noqa: S310 (scheme checked in __init__)
            f"{self.base_url}/oauth/token",
            data=payload,
            headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
            method="POST",
        )
        data = self._open(request) or {}
        token = data.get("access_token")
        if not token:
            raise KohaError("Koha did not return an access token")
        self._token = token
        self._token_expires_at = time.monotonic() + max(30, int(data.get("expires_in", 3600)) - 30)
        return token

    def get(self, path: str, params: dict[str, str] | None = None) -> Any:
        url = f"{self.base_url}/{path.lstrip('/')}"
        if params:
            url = f"{url}?{urllib.parse.urlencode(params)}"
        headers = {"Accept": "application/json"}
        auth = self._auth_header()
        if auth:
            headers["Authorization"] = auth
        request = urllib.request.Request(url, headers=headers)  # noqa: S310 (scheme checked in __init__)
        return self._open(request)

    # -- API --------------------------------------------------------------

    def find_patron(self, cardnumber: str) -> KohaPatron | None:
        results = self.get("patrons", {"cardnumber": cardnumber})
        if not isinstance(results, list):
            raise KohaError("Unexpected response from Koha's patrons endpoint")
        for item in results:
            if str(item.get("cardnumber", "")).strip() == cardnumber.strip():
                return KohaPatron.from_api(item)
        return None


def is_configured() -> bool:
    return bool(settings.KOHA["API_URL"])


def get_client() -> KohaClient | None:
    config = settings.KOHA
    if not config["API_URL"]:
        return None
    return KohaClient(
        config["API_URL"],
        client_id=config["CLIENT_ID"],
        client_secret=config["CLIENT_SECRET"],
        username=config["USERNAME"],
        password=config["PASSWORD"],
        timeout=config["TIMEOUT"],
    )
