"""Credentials for Cornell's course gateway. The setup command runs entirely locally."""

import getpass
import os
import re
import stat
import sys
import tempfile
import warnings
from pathlib import Path

GATEWAY_URL = "https://api.ai.it.cornell.edu/"
COURSE_MODEL = "openai.gpt-4o"
_MAX_KEY_BYTES = 4096


def _key_file():
    return Path.home() / "Library/Application Support/CourseCompass/credentials/cornell-api-key"


def _token(text):
    value = text.strip()
    if len(value) > _MAX_KEY_BYTES or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", value):
        return None
    return value


def _read_file(path, *, installed=False):
    flags = os.O_RDONLY | os.O_NONBLOCK
    if installed:
        flags |= os.O_NOFOLLOW
    with os.fdopen(os.open(path, flags), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_KEY_BYTES:
            return None
        if installed and (info.st_uid != os.getuid() or info.st_mode & 0o077):
            return None
        return _token(stream.read(_MAX_KEY_BYTES + 1).decode("utf-8-sig"))


def load_course_key():
    """Return only a Cornell credential explicitly configured for this application."""
    if os.environ.get("CORNELL_AI_API_KEY"):
        return _token(os.environ["CORNELL_AI_API_KEY"])
    path = _key_file()
    try:
        directory = path.parent.lstat()
        if not stat.S_ISDIR(directory.st_mode) or directory.st_uid != os.getuid() or directory.st_mode & 0o077:
            return None
        return _read_file(path, installed=True)
    except (OSError, UnicodeError):
        return None


def _install(key):
    path = _key_file()
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    directory = path.parent.lstat()
    if not stat.S_ISDIR(directory.st_mode) or directory.st_uid != os.getuid():
        raise PermissionError("Unsafe credential directory")
    path.parent.chmod(0o700)
    fd, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="ascii") as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(key)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def main(args=None):
    args = sys.argv[1:] if args is None else args
    usage = 'Usage: open Connect-Cornell.command or run ./Connect-Cornell.command "/path/to/your-key.txt"'
    if args in (["--help"], ["-h"]):
        print(usage)
        return 0
    if len(args) > 1 or (args and args[0].startswith("-")):
        print(usage, file=sys.stderr)
        return 2
    try:
        if args:
            key = _read_file(Path(args[0]).expanduser())
        else:
            if not sys.stdin.isatty():
                print(usage, file=sys.stderr)
                return 2
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                raw = getpass.getpass("Enter your Cornell AI Gateway key (hidden input, press Enter to cancel): ")
            if not raw.strip():
                print("Cancelled.")
                return 0
            key = _token(raw)
        if not key:
            print("Enter a single-line key or choose a text file that contains only the key.", file=sys.stderr)
            return 1
        _install(key)
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.")
        return 0
    except (OSError, UnicodeError, getpass.GetPassWarning):
        print("Could not read or save the key. Check the file path and permissions.", file=sys.stderr)
        return 1
    print("The Cornell key was saved on this computer. Open CourseCompass or click Reconnect Cornell AI.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
