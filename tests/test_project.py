import importlib
import os

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.core.management.base import CommandError

import seedshelf
from seedshelf.catalog.models import SeedLot, Variety
from seedshelf.circulation.models import Loan, SeedReturn
from seedshelf.germination.models import GerminationTest
from seedshelf.version import BuildInfo, build_info


def test_version_is_semver():
    parts = seedshelf.__version__.split(".")
    assert len(parts) == 3 and all(part.isdigit() for part in parts)


def test_build_info(monkeypatch):
    monkeypatch.setenv("SEEDSHELF_BUILD", "42")
    monkeypatch.setenv("SEEDSHELF_COMMIT", "0123456789abcdef")
    info = build_info()
    assert info.full == f"{seedshelf.__version__}+42"
    assert info.short_commit == "0123456"
    assert info.as_dict()["build"] == "42"
    assert BuildInfo("1.0.0", "dev", "").full == "1.0.0+dev"


def test_settings_need_a_secret_key_outside_debug(monkeypatch):
    import seedshelf.settings as project_settings

    monkeypatch.delenv("SEEDSHELF_SECRET_KEY", raising=False)
    monkeypatch.setenv("SEEDSHELF_DEBUG", "0")
    with pytest.raises(ImproperlyConfigured):
        importlib.reload(project_settings)
    monkeypatch.setenv("SEEDSHELF_DEBUG", "1")
    reloaded = importlib.reload(project_settings)
    assert reloaded.SECRET_KEY.startswith("django-insecure")
    assert reloaded.STORAGES["staticfiles"]["BACKEND"].endswith("StaticFilesStorage")
    monkeypatch.setenv("SEEDSHELF_SECRET_KEY", "x" * 60)
    monkeypatch.setenv("SEEDSHELF_DEBUG", "0")
    monkeypatch.setenv("SEEDSHELF_BEHIND_PROXY", "1")
    monkeypatch.setenv("SEEDSHELF_ALLOWED_HOSTS", "seeds.example.org, kiosk.local")
    reloaded = importlib.reload(project_settings)
    assert reloaded.SECURE_PROXY_SSL_HEADER == ("HTTP_X_FORWARDED_PROTO", "https")
    assert reloaded.ALLOWED_HOSTS == ["seeds.example.org", "kiosk.local"]
    assert reloaded.SESSION_COOKIE_SECURE


def test_dotenv_loader(tmp_path, monkeypatch):
    from seedshelf.settings import _load_dotenv, env_bool, env_int, env_list

    env_file = tmp_path / ".env"
    env_file.write_text("# comment\nSEEDSHELF_TEST_A='quoted'\nNOEQUALS\n\nSEEDSHELF_TEST_B=2\n")
    monkeypatch.setenv("SEEDSHELF_TEST_B", "already set")
    _load_dotenv(env_file)
    _load_dotenv(tmp_path / "missing")
    assert os.environ["SEEDSHELF_TEST_A"] == "quoted"
    assert os.environ["SEEDSHELF_TEST_B"] == "already set"
    monkeypatch.setenv("SEEDSHELF_TEST_FLAG", "yes")
    assert env_bool("SEEDSHELF_TEST_FLAG")
    assert env_bool("SEEDSHELF_TEST_MISSING", True)
    assert env_int("SEEDSHELF_TEST_MISSING", 7) == 7
    assert env_list("SEEDSHELF_TEST_MISSING", "a, b,,") == ["a", "b"]
    monkeypatch.delenv("SEEDSHELF_TEST_A")


@pytest.mark.django_db
def test_demo_command():
    call_command("seedshelf_demo", verbosity=0)
    assert Variety.objects.count() == 22
    assert SeedLot.objects.filter(status=SeedLot.Status.AVAILABLE).exists()
    assert SeedLot.objects.filter(parent__isnull=False).exists()
    assert Loan.objects.exists()
    assert SeedReturn.objects.filter(status=SeedReturn.Status.SUBMITTED).exists()
    assert GerminationTest.objects.filter(status=GerminationTest.Status.RUNNING).exists()
    with pytest.raises(CommandError):
        call_command("seedshelf_demo", verbosity=0)
    call_command("seedshelf_demo", "--reset", verbosity=0)
    assert Variety.objects.count() == 22


@pytest.mark.django_db
def test_demo_login_only_in_debug(settings, client):
    from django.contrib.auth import get_user_model

    with pytest.raises(CommandError, match="SEEDSHELF_DEBUG"):
        call_command("seedshelf_demo", "--create-login", verbosity=0)
    assert not Variety.objects.exists()
    settings.DEBUG = True
    call_command("seedshelf_demo", "--create-login", verbosity=0)
    call_command("seedshelf_demo", "--reset", "--create-login", verbosity=0)  # safe to run again
    user = get_user_model().objects.get(username="demo")
    assert user.is_superuser and user.is_staff
    assert client.login(username="demo", password="seedshelf-demo")


@pytest.mark.django_db
def test_public_demo_mode(settings, client):
    from django.contrib.auth import get_user_model

    settings.SEEDSHELF_PUBLIC_DEMO = True
    settings.SEEDSHELF_KIOSK_REQUIRE_ENROLLMENT = False
    call_command("seedshelf_demo", "--create-login", verbosity=0)
    user = get_user_model().objects.get(username="demo")
    # A volunteer, not an admin: visitors can't reach the admin or change accounts.
    assert not user.is_staff and not user.is_superuser
    login_page = client.get("/accounts/login/").content.decode()
    assert "Public demo" in login_page and "seedshelf-demo" in login_page
    assert "Public demo" in client.get("/").content.decode()
    assert "Public demo: resets on restart" in client.get("/kiosk/").content.decode()
    assert client.login(username="demo", password="seedshelf-demo")
    assert client.get("/staff/").status_code == 200
    assert client.get("/admin/").status_code == 302


@pytest.mark.django_db
def test_no_demo_banner_by_default(client):
    assert "Public demo" not in client.get("/").content.decode()


@pytest.mark.django_db
def test_admin_pages(admin_client):
    call_command("seedshelf_demo", verbosity=0)
    for url in [
        "/admin/",
        "/admin/catalog/crop/",
        "/admin/catalog/variety/",
        "/admin/catalog/seedlot/",
        "/admin/catalog/seedlot/add/",
        "/admin/circulation/checkout/",
        "/admin/circulation/seedreturn/",
        "/admin/circulation/borrower/",
        "/admin/germination/germinationtest/",
        "/admin/core/libraryprofile/",
        "/admin/core/libraryprofile/1/change/",
    ]:
        assert admin_client.get(url).status_code == 200, url
    assert admin_client.get("/admin/core/libraryprofile/add/").status_code == 403


def test_manage_entry_points(monkeypatch, capsys):
    import seedshelf.__main__ as entry

    monkeypatch.setattr("sys.argv", ["seedshelf", "--version"])
    entry.main()
    assert capsys.readouterr().out.strip()
