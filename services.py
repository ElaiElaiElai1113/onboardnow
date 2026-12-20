"""Independent, loopback-only development services."""

import os
import subprocess
import sys

from backend.db import DATA, LOCAL, ROOT


def launch(kind):
    if kind == "calendar":
        cmd = [
            sys.executable,
            "-m",
            "radicale",
            "--config",
            "",
            "--server-hosts",
            "127.0.0.1:5249",
            "--auth-type",
            "none",
            "--storage-filesystem-folder",
            DATA / "calendar",
            "--logging-level",
            "warning",
        ]
    elif kind == "model":
        model = LOCAL / "model"
        cmd = [
            model / "llama/llama-server.exe",
            "-m",
            model / "qwen.gguf",
            "--host",
            "127.0.0.1",
            "--port",
            "8294",
            "-c",
            "4096",
            "-t",
            "6",
            "--no-webui",
            "--no-warmup",
        ]
    elif kind == "mail":
        cmd = [
            LOCAL / "mailpit/mailpit.exe",
            "--listen",
            "127.0.0.1:8127",
            "--smtp",
            "127.0.0.1:1028",
            "--database",
            DATA / "preview.db",
        ]
    elif kind == "flows":
        os.environ.update(
            N8N_USER_FOLDER=str(DATA / "automation"),
            N8N_PORT="5692",
            N8N_LISTEN_ADDRESS="127.0.0.1",
            N8N_HOST="127.0.0.1",
            N8N_DIAGNOSTICS_ENABLED="false",
            N8N_VERSION_NOTIFICATIONS_ENABLED="false",
            N8N_TEMPLATES_ENABLED="false",
            N8N_PERSONALIZATION_ENABLED="false",
            N8N_DISABLE_UI="true",
            N8N_PUBLIC_API_DISABLED="true",
            EXECUTIONS_DATA_SAVE_ON_SUCCESS="none",
            GENERIC_TIMEZONE="Asia/Manila",
            N8N_RUNNERS_BROKER_PORT="5693",
        )
        cmd = ["node", LOCAL / "runtime/node_modules/n8n/bin/n8n"]
        subprocess.run(
            [
                *cmd,
                "import:workflow",
                "--separate",
                "--input=" + str(ROOT / "workflows"),
            ],
            check=True,
        )
        for f in (ROOT / "workflows").glob("*.json"):
            subprocess.run([*cmd, "publish:workflow", "--id=" + f.stem], check=True)
        cmd.append("start")
    else:
        raise ValueError(kind)
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    launch(sys.argv[1])
