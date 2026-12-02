import os
import stat

import pytest

from coursecompass.agent import cornell


@pytest.fixture
def key_file(tmp_path, monkeypatch):
    target = tmp_path / "credentials/cornell-api-key"
    monkeypatch.setattr(cornell, "_key_file", lambda: target)
    monkeypatch.delenv("CORNELL_AI_API_KEY", raising=False)
    return target


def test_import_rotate_and_limit_permissions(key_file, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("OPENAI_API_KEY", "unrelated-provider")
    assert cornell.load_course_key() is None
    source = tmp_path / "class-key.txt"
    source.write_bytes(b"\xef\xbb\xbfsk-test-first\r\n")
    assert cornell.main([str(source)]) == 0
    assert cornell.load_course_key() == "sk-test-first"
    assert stat.S_IMODE(key_file.stat().st_mode) == 0o600
    assert stat.S_IMODE(key_file.parent.stat().st_mode) == 0o700
    original = key_file.stat().st_ino
    source.write_text("sk-test-second")
    assert cornell.main([str(source)]) == 0
    assert key_file.stat().st_ino != original
    assert cornell.load_course_key() == "sk-test-second"
    monkeypatch.setenv("CORNELL_AI_API_KEY", "sk-test-environment")
    assert cornell.load_course_key() == "sk-test-environment"
    assert "sk-test-" not in str(capsys.readouterr())


def test_bad_import_or_cancel_preserves_existing_key(key_file, tmp_path, monkeypatch, capsys):
    source = tmp_path / "source.txt"
    source.write_text("sk-test-working")
    assert cornell.main([str(source)]) == 0
    source.write_text("sk-test-bad\nsecond line")
    assert cornell.main([str(source)]) == 1
    assert cornell.main([str(tmp_path / "sk-test-missing")]) == 1
    monkeypatch.setattr(cornell.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(cornell.getpass, "getpass", lambda _: "")
    assert cornell.main([]) == 0
    assert cornell.load_course_key() == "sk-test-working"
    assert "sk-test-" not in str(capsys.readouterr())


def test_do_not_load_insecure_or_linked_saved_credential(key_file, tmp_path):
    key_file.parent.mkdir(mode=0o700)
    source = tmp_path / "source.txt"
    source.write_text("sk-test-secret")
    source.chmod(0o600)
    key_file.symlink_to(source)
    assert cornell.load_course_key() is None
    key_file.unlink()
    key_file.write_text("sk-test-secret")
    key_file.chmod(0o644)
    assert cornell.load_course_key() is None
    os.chmod(key_file, 0o600)
    key_file.parent.chmod(0o755)
    assert cornell.load_course_key() is None
