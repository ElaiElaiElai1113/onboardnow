"""Download and verify the optional local model and Windows runtime."""

import subprocess
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
from pathlib import Path
from zipfile import ZipFile

home = Path(__file__).resolve().parent / ".local" / "model"
home.mkdir(exist_ok=True, parents=True)
url = "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf?download=true"
model_hash = "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"
runtime_hash = "efbf88ad0acd55fb7c34109fd4a0cf3b29c7b68aa9da56e6943f53456c8185a2"
size, chunk = 1117320736, 8 * 1024 * 1024


def valid(path, expected):
    if not path.is_file():
        return False
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest() == expected


def fetch(target, *args):
    subprocess.run(
        ["curl.exe", "-fsSL", "--retry", "3", "--max-time", "90", "-o", target, *args],
        check=True,
    )


def part(start):
    end = min(start + chunk, size) - 1
    path = home / f"qwen-{start}.part"
    if not path.exists() or path.stat().st_size != end - start + 1:
        fetch(path, "-r", f"{start}-{end}", url)
    if path.stat().st_size != end - start + 1:
        raise ValueError(f"Unexpected size at {start}")
    return path


if __name__ == "__main__":
    archive = home / "llama.zip"
    if not valid(archive, runtime_hash):
        fetch(
            archive,
            "https://github.com/ggml-org/llama.cpp/releases/download/b13525/llama-b13525-bin-win-cpu-x64.zip",
        )
    if not valid(archive, runtime_hash):
        raise ValueError("Unexpected runtime hash")
    if not (home / "llama/llama-server.exe").exists():
        with ZipFile(archive) as z:
            z.extractall(home / "llama")
    model = home / "qwen.gguf"
    if not valid(model, model_hash):
        with ThreadPoolExecutor(6) as pool:
            parts = list(pool.map(part, range(0, size, chunk)))
        with model.open("wb") as out:
            for p in parts:
                out.write(p.read_bytes())
        if not valid(model, model_hash):
            raise ValueError("Unexpected model hash")
        for p in parts:
            p.unlink()
    print("Verified runtime archive and model")

    inbox = home.parent / "mailpit"
    package = home.parent / "mailpit-windows-amd64.zip"
    expected = "e36a51e1386a7360e9af6e95e18e6fd5d92f55b12c4c5ea5fe10c24d6203f76c"
    if not valid(package, expected):
        fetch(
            package,
            "https://github.com/axllent/mailpit/releases/download/v1.30.2/mailpit-windows-amd64.zip",
        )
    if not valid(package, expected):
        raise ValueError("Unexpected Mailpit hash")
    if not (inbox / "mailpit.exe").exists():
        with ZipFile(package) as z:
            z.extractall(inbox)
    print("Verified Mailpit archive")
