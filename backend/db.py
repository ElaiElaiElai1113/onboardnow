import os
import secrets
import subprocess
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

ROOT = Path(__file__).resolve().parents[1]
LOCAL = (ROOT / ".local").resolve()
DATA = LOCAL / "data"
PG = ROOT / "node_modules/@embedded-postgres/windows-x64/native/bin"
DATA.mkdir(parents=True, exist_ok=True)


def connect():
    return psycopg.connect(
        host="127.0.0.1",
        port=56749,
        user="onboard",
        password=(DATA / "pg.key").read_text().strip(),
        dbname=os.getenv("ONBOARD_TEST_DB", "postgres"),
        connect_timeout=3,
        row_factory=dict_row,
    )


def schema(c):
    c.execute("""create table if not exists templates (id text primary key, agency text not null, spec jsonb not null);
    create table if not exists projects (id text primary key, agency text not null, token text unique not null, body jsonb not null,
      created timestamptz default now(),updated timestamptz default now());
    create table if not exists events (id bigint generated always as identity primary key, project text references projects on delete cascade,
      label text not null, at timestamptz default clock_timestamp());
    create table if not exists jobs (id bigint generated always as identity primary key, project text references projects on delete cascade,
      kind text not null, key text unique not null, state text default 'queued', attempt int default 0,
      next_at timestamptz default now(), error text, simulated boolean default false, receipt jsonb,updated timestamptz default now());
    create index if not exists runnable on jobs(next_at,id) where state in ('queued','running');
    create table if not exists receipts (task text primary key, payload jsonb not null);""")


def ctl(*args):
    return subprocess.run(
        [PG / "pg_ctl.exe", "-D", DATA / "pg", *args],
        check=False,
        stdout=subprocess.DEVNULL,
    ).returncode


def setup():
    if not (DATA / "pg/PG_VERSION").exists():
        (DATA / "pg.key").write_text(secrets.token_urlsafe(32))
        subprocess.run(
            [
                PG / "initdb.exe",
                "-D",
                DATA / "pg",
                "-U",
                "onboard",
                "-A",
                "scram-sha-256",
                "--pwfile",
                DATA / "pg.key",
                "--locale=C",
                "-E",
                "UTF8",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
    if ctl("status") and ctl(
        "-l", DATA / "postgres.log", "-o", "-p 56749 -h 127.0.0.1", "start"
    ):
        raise RuntimeError("Check .local/data/postgres.log")
    with connect() as c:
        schema(c)


def log(c, id, label):
    c.execute("insert into events(project,label) values(%s,%s)", (id, label))


def queue(c, id, kind, suffix="", sim=False):
    c.execute(
        """insert into jobs(project,kind,key,simulated) values(%s,%s,%s,%s)
    on conflict(key) do nothing""",
        (id, kind, f"{id}-{kind}-{suffix}", sim),
    )


@contextmanager
def edit(c, id):
    row = c.execute(
        "select body from projects where id=%s for update", (id,)
    ).fetchone()
    if not row:
        raise LookupError("Project not found")
    p = row["body"]
    yield p
    c.execute("update projects set body=%s,updated=now() where id=%s", (Jsonb(p), id))


if __name__ == "__main__":
    setup()
