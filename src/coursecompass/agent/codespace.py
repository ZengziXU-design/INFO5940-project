"""Call the course helper over a private GitHub Codespaces loopback port forward."""

import atexit
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx

LIMIT = 32_768
LOCAL_URL = "http://127.0.0.1:18767"


def configured_name():
    """A named Codespace overrides the direct credential; an explicit empty env selects direct."""
    selection = os.environ.get("COURSECOMPASS_CORNELL_CODESPACE")
    if selection is None:
        path = Path.home() / "Library/Application Support/CourseCompass/cornell-codespace"
        try:
            with path.open(encoding="ascii") as stream:
                selection = stream.read(66)
                if stream.read(1):
                    raise ValueError("Invalid saved Codespace name.")
        except FileNotFoundError:
            return ""
        except (OSError, UnicodeError):
            raise ValueError("Invalid saved Codespace name.") from None
    name = selection.strip()
    if name and not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", name):
        raise ValueError("Invalid Codespace name.")
    return name


def gh_executable():
    for candidate in (
        shutil.which("gh"),
        Path.home() / "Library/Application Support/CourseCompass/tools/bin/gh",
        "/opt/homebrew/bin/gh",
        "/usr/local/bin/gh",
    ):
        if candidate and os.access(candidate, os.X_OK) and Path(candidate).is_file():
            return str(candidate)
    raise ValueError("GitHub CLI is unavailable.")


def _json_reply(client, method, path, **kwargs):
    with client.stream(method, path, **kwargs) as response:
        response.raise_for_status()
        if response.headers.get("content-type", "").split(";")[0] != "application/json":
            raise ValueError("Unexpected service on the forwarded port.")
        body = bytearray()
        for chunk in response.iter_bytes(chunk_size=4096):
            body.extend(chunk)
            if len(body) > LIMIT:
                raise ValueError("Course helper reply too large.")
    return json.loads(body)


def _same_codespace(client, name):
    return _json_reply(client, "GET", "/health") == {
        "service": "coursecompass-inference-v1", "codespace": name,
    }


def tunnel_status(name):
    """Probe the saved destination without sending a message or invoking the model."""
    try:
        with httpx.Client(base_url=LOCAL_URL, timeout=0.8, trust_env=False, follow_redirects=False) as client:
            return "connected" if _same_codespace(client, name) else "wrong_codespace"
    except httpx.TransportError:
        return "tunnel_down"
    except (httpx.HTTPStatusError, ValueError):
        return "wrong_codespace"


class Forwarder:
    """Own at most one CLI child and reuse any already-running external forward."""

    def __init__(self):
        self.lock = threading.Lock()
        self.process = None

    def reconnect(self, name):
        with self.lock:
            status = tunnel_status(name)
            if status != "tunnel_down":
                return status
            if self.process is None or self.process.poll() is not None:
                try:
                    self.process = subprocess.Popen(
                        [gh_executable(), "codespace", "ports", "forward", "18766:18767", "-c", name],
                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    )
                except (OSError, ValueError):
                    return "missing_cli"
            deadline = time.monotonic() + 4
            while self.process.poll() is None and time.monotonic() < deadline:
                time.sleep(0.2)
                status = tunnel_status(name)
                if status != "tunnel_down":
                    return status
            return "tunnel_down"

    def close(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()


forwarder = Forwarder()
atexit.register(forwarder.close)


class GatewayHTTPError(ValueError):
    def __init__(self, status_code):
        self.status_code = status_code
        super().__init__(f"Cornell returned HTTP {status_code}.")


def request(name, operation, content):

    payload = json.dumps({"operation": operation, "context": json.loads(content)}, ensure_ascii=False).encode()
    if len(payload) > LIMIT:
        raise ValueError("Course request too large.")
    try:
        timeout = 28 if operation == "translate_description" else 17
        with httpx.Client(base_url=LOCAL_URL, timeout=timeout, trust_env=False,
                          follow_redirects=False) as client:
            if not _same_codespace(client, name):
                raise ValueError("The forwarded service is not the selected Codespace.")
            reply = _json_reply(client, "POST", "/infer",
                                headers={"Content-Type": "application/json", "X-CourseCompass-Codespace": name},
                                content=payload)
    except (httpx.HTTPError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Private Cornell forwarding is unavailable.") from exc
    if isinstance(reply, dict) and set(reply) == {"result"} and isinstance(reply["result"], dict):
        return reply["result"]
    if isinstance(reply, dict) and set(reply) == {"error"} and isinstance(reply["error"], str):
        status = re.fullmatch(r"http_([45][0-9]{2})", reply["error"])
        if status:
            raise GatewayHTTPError(int(status[1]))
    raise ValueError("The course helper could not complete the model request.")


def main():
    try:
        name = configured_name()
        cli = gh_executable()
        if not name:
            raise ValueError("Please select your course Codespace first.")
        print(f"Connecting to {name}. Keep this window open while using Cornell inference.", flush=True)
        os.execv(cli, [cli, "codespace", "ports", "forward", "18766:18767", "-c", name])
    except (OSError, ValueError) as exc:
        print(f"Cannot start private port forwarding: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
