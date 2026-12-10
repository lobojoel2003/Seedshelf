import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

pytestmark = pytest.mark.django_db


def test_render_named_lots(tmp_path, lot):
    out = tmp_path / "labels.pdf"
    call_command("seedshelf_labels", lot.code.lower(), "--copies", "3", "--output", str(out), verbosity=0)
    assert out.read_bytes().startswith(b"%PDF")


def test_render_queue_as_zpl_and_mark_printed(tmp_path, lot, capsys):
    out = tmp_path / "labels.zpl"
    call_command(
        "seedshelf_labels",
        "--queue",
        "--format",
        "zpl-2.25x1.25",
        "--base-url",
        "https://x.org",
        "--output",
        str(out),
        "--mark-printed",
    )
    assert out.read_text().count("^XA") == 10  # one per packet on hand
    lot.refresh_from_db()
    assert not lot.labels_need_reprint
    assert "Wrote 10 label(s)" in capsys.readouterr().out
    with pytest.raises(CommandError, match="No lots"):
        call_command("seedshelf_labels", "--queue", "--output", str(out))


def test_render_available(tmp_path, lot, capsys):
    out = tmp_path / "all.pdf"
    call_command("seedshelf_labels", "--available", "--output", str(out))
    assert "QR codes will hold a relative link" in capsys.readouterr().err


def test_errors(tmp_path, lot):
    with pytest.raises(CommandError, match="Unknown lot code"):
        call_command("seedshelf_labels", "NOPE-00-000", "--output", str(tmp_path / "x.pdf"))
    with pytest.raises(CommandError, match="--queue"):
        call_command("seedshelf_labels", "--output", str(tmp_path / "x.pdf"))
