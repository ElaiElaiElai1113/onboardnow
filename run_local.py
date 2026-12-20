"""Start the Windows preview, retaining all demo data between runs."""

import socket
import subprocess
import sys
import time
from contextlib import ExitStack

from backend import db, providers


def listening(port):
    with socket.socket() as sock:
        sock.settimeout(0.25)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def run():
    ports = {"flows": 5692, "calendar": 5249, "mail": 8127, "model": 8294}
    if listening(8260):
        print(
            "Open http://127.0.0.1:8260 if the preview is already running. Otherwise check port 8260."
        )
        return
    for port in [8261, 1028, 5693, *ports.values()]:
        if listening(port):
            raise RuntimeError(
                f"Port {port} is occupied. Check for an existing service."
            )
    if not (db.ROOT / "dist/index.html").exists():
        raise RuntimeError("Run npm run build first")
    db.setup()
    with ExitStack() as stack:
        children = []

        def cleanup():
            for child in reversed(children):
                if child.poll() is None:
                    subprocess.run(
                        ["taskkill.exe", "/PID", str(child.pid), "/T", "/F"],
                        check=False,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )

        stack.callback(cleanup)
        for name in ports:
            log = stack.enter_context((db.LOCAL / (name + ".log")).open("w"))
            children.append(
                subprocess.Popen(
                    [sys.executable, "services.py", name],
                    cwd=db.ROOT,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
            )
        print(
            "Waiting for local services. The first n8n start can take several minutes.",
            flush=True,
        )
        for _ in range(240):
            for name, child in zip(ports, children):
                if child.poll() is not None:
                    raise RuntimeError("See .local/" + name + ".log")
            if all(listening(port) for port in ports.values()) and all(
                providers.health().values()
            ):
                break
            time.sleep(1)
        else:
            raise TimeoutError("Check service logs in .local")
        print("OnboardNow at http://127.0.0.1:8260 · Ctrl+C to stop", flush=True)
        app = subprocess.Popen([sys.executable, "start.py"], cwd=db.ROOT)
        children.append(app)
        app.wait()


if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        pass
