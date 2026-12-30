"""
Viperball desktop launcher.

Runs the same FastAPI app the website runs, but on 127.0.0.1, with the save
database in the player's own app data folder, inside a native window when
pywebview is available. This is the entry point the packaged Windows and Mac
builds start from. It makes no changes to game code: the game already honors
VIPERBALL_DB_PATH, and NiceGUI honors NICEGUI_STORAGE_PATH, so the launcher
only has to set both before importing main.

Run it from a checkout too: python desktop/launcher.py
Flags:
  --no-window   serve only, print the URL (used by tests and headless checks)
  --browser     skip the native window and open the default browser
  --port N      fixed port instead of a free one
  --data-dir D  override the save folder (also VIPERBALL_DATA_DIR)
"""

from __future__ import annotations

import argparse
import logging
import os
import socket
import sys
import threading
import time
import urllib.request


APP_NAME = "Viperball"


def user_data_dir() -> str:
    """Per user save folder: AppData on Windows, Application Support on Mac,
    XDG data home elsewhere. Overridable with VIPERBALL_DATA_DIR."""
    override = os.environ.get("VIPERBALL_DATA_DIR")
    if override:
        return os.path.abspath(os.path.expanduser(override))
    home = os.path.expanduser("~")
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.join(home, "AppData", "Roaming")
        return os.path.join(base, APP_NAME)
    if sys.platform == "darwin":
        return os.path.join(home, "Library", "Application Support", APP_NAME)
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share")
    return os.path.join(base, APP_NAME.lower())


def _setup_dirs_and_env(data_dir: str) -> None:
    os.makedirs(data_dir, exist_ok=True)
    # The game reads VIPERBALL_DB_PATH at import time (engine/db.py), so both
    # must be set before `import main` below. A player who set their own
    # VIPERBALL_DB_PATH keeps it.
    os.environ.setdefault(
        "VIPERBALL_DB_PATH", os.path.join(data_dir, "viperball.db")
    )
    storage = os.path.join(data_dir, "nicegui-storage")
    os.makedirs(storage, exist_ok=True)
    os.environ.setdefault("NICEGUI_STORAGE_PATH", storage)


def _setup_logging(data_dir: str) -> None:
    """Windowed builds have no console, so keep a log file beside the saves."""
    log_path = os.path.join(data_dir, "viperball.log")
    handlers: list[logging.Handler] = [
        logging.FileHandler(log_path, encoding="utf-8")
    ]
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler())
    else:
        # In a console=False PyInstaller build stdout/stderr are None and any
        # stray print() would raise. Point them at the log file.
        log_file = open(log_path, "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = log_file
    logging.basicConfig(
        level=logging.INFO,
        handlers=handlers,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
        force=True,
    )


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _repo_root() -> str:
    """The folder main.py lives in: the bundle dir when frozen, the repo
    checkout when run from source."""
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _start_server(port: int):
    """Import the game and serve it on 127.0.0.1 in a background thread."""
    root = _repo_root()
    if root not in sys.path:
        sys.path.insert(0, root)

    import main  # noqa: F401 — chdirs to its own folder and mounts everything
    import uvicorn

    config = uvicorn.Config(
        main.fastapi_app,
        host="127.0.0.1",
        port=port,
        workers=1,
        log_level="info",
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, name="viperball-server", daemon=True)
    thread.start()
    return server, thread


def _wait_until_up(url: str, timeout: float = 60.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status < 500:
                    return True
        except Exception:
            time.sleep(0.3)
    return False


def _open_window(url: str) -> bool:
    """Native app window via pywebview. Returns False if unavailable."""
    try:
        import webview  # type: ignore
    except Exception:
        return False
    webview.create_window(
        APP_NAME, url, width=1440, height=920, min_size=(1000, 700)
    )
    webview.start()  # blocks until the window is closed
    return True


def main_entry() -> int:
    parser = argparse.ArgumentParser(description="Viperball desktop launcher")
    parser.add_argument("--no-window", action="store_true", help="serve only")
    parser.add_argument("--browser", action="store_true", help="use the default browser")
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--data-dir", default=None)
    args = parser.parse_args()

    data_dir = args.data_dir or user_data_dir()
    _setup_dirs_and_env(data_dir)
    _setup_logging(data_dir)
    log = logging.getLogger("viperball.desktop")
    log.info("Save folder: %s", data_dir)

    port = args.port or _free_port()
    url = f"http://127.0.0.1:{port}/stats/"

    server, thread = _start_server(port)
    if not _wait_until_up(url):
        log.error("The game server did not come up on %s", url)
        return 1
    log.info("Viperball is running at %s", url)

    if args.no_window:
        print(url, flush=True)
        try:
            while thread.is_alive():
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
    else:
        opened = False
        if not args.browser:
            opened = _open_window(url)
        if not opened:
            import webbrowser

            webbrowser.open(url)
            print(f"Viperball is running at {url}", flush=True)
            print("Close this window to quit the game.", flush=True)
            try:
                while thread.is_alive():
                    time.sleep(0.5)
            except KeyboardInterrupt:
                pass

    # Window closed or interrupted: stop the server and exit. NiceGUI keeps
    # background threads alive, so finish with a hard exit after a grace join.
    server.should_exit = True
    thread.join(timeout=5)
    log.info("Viperball closed.")
    logging.shutdown()
    os._exit(0)


if __name__ == "__main__":
    sys.exit(main_entry())
