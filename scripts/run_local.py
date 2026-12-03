"""Run both CourseCompass processes until interrupted. Designed for a local laptop."""

import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import time
import tomllib
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def port_in_use(port):
    with socket.socket() as sock:
        return sock.connect_ex(("127.0.0.1", port)) == 0


def http_get(url):
    with urllib.request.urlopen(url, timeout=1) as response:
        return response.read()


def await_ready(url, process, seconds=25):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if process.poll() is not None:
            raise RuntimeError(
                f"Process exited during startup. See the messages above. ({process.returncode})"
            )
        try:
            http_get(url)
            return
        except (OSError, urllib.error.URLError):
            time.sleep(0.15)
    raise RuntimeError(f"Startup timed out waiting for {url}")


def installed_release(api_port, ui_port):
    try:
        info = json.loads(http_get(f"http://127.0.0.1:{api_port}/openapi.json"))["info"]
        if (
            info["title"] == "CourseCompass"
            and http_get(f"http://127.0.0.1:{ui_port}/_stcore/health").strip() == b"ok"
        ):
            return info["version"]
    except (OSError, ValueError, KeyError):
        pass
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--api-port", type=int, default=8000)
    parser.add_argument("--ui-port", type=int, default=8501)
    args = parser.parse_args()
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    release = installed_release(args.api_port, args.ui_port)
    if (args.api_port, args.ui_port) == (8000, 8501):
        # Each older running release may still hold an in-memory student timetable.
        while release and release != version and args.ui_port < 65535:
            args.api_port += 1
            args.ui_port += 1
            release = installed_release(args.api_port, args.ui_port)
    api = f"http://127.0.0.1:{args.api_port}"
    ui = f"http://127.0.0.1:{args.ui_port}"
    if port_in_use(args.api_port) or port_in_use(args.ui_port):
        if release == version:
            print(f"CourseCompass is already running at {ui}", flush=True)
            if not args.no_browser:
                webbrowser.open(ui)
            return 0
        print(
            "A local port is in use. Close the other service or choose --api-port and --ui-port.",
            file=sys.stderr,
        )
        return 1
    env = {
        **os.environ,
        "PYTHONPATH": str(ROOT / "src"),
        "COURSECOMPASS_API_URL": api + "/api/v1",
        "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false",
        "PYTHONUNBUFFERED": "1",
    }
    children = []

    def stop(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    try:
        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "coursecompass.api.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(args.api_port),
                "--no-access-log",
            ],
            cwd=ROOT,
            env=env,
        )
        children.append(server)
        await_ready(api + "/openapi.json", server)
        frontend = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                str(ROOT / "src/coursecompass/ui/app.py"),
                "--server.address=127.0.0.1",
                f"--server.port={args.ui_port}",
                "--server.headless=true",
                "--server.fileWatcherType=none",
                "--browser.gatherUsageStats=false",
            ],
            cwd=ROOT,
            env=env,
        )
        children.append(frontend)
        await_ready(ui + "/_stcore/health", frontend)
        print(f"CourseCompass is ready at {ui}. Leave this window open. Press Ctrl-C to stop.", flush=True)
        if not args.no_browser:
            webbrowser.open(ui)
        while all(child.poll() is None for child in children):
            time.sleep(0.5)
        return 1
    except KeyboardInterrupt:
        return 0
    except (OSError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    finally:
        for child in reversed(children):
            if child.poll() is None:
                child.terminate()
        for child in children:
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__ == "__main__":
    sys.exit(main())
