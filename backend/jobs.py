"""One local dispatcher. PostgreSQL advisory lock prevents competing external writes."""

import logging
import time
from datetime import UTC, datetime, timedelta

from . import providers as svc
from .db import Jsonb, connect, edit, log, queue


def now():
    return datetime.now(UTC)


def missing(p):
    return [k for k, v in p["access"].items() if v == "Requested"] + (
        []
        if p["files"]
        else ["Move-in notes" if p.get("template") == "movein" else "Brand assets"]
    )


def complete(p):
    return (
        p["phase"] == "Active"
        and p["files"]
        and all(x == "Verified" for x in p["access"].values())
        and all(t["done"] for t in p["tasks"])
    )


def schedule(c):
    for row in c.execute("select id,body from projects where body->>'phase'='Active'"):
        p = row["body"]
        if missing(p) and p.get("due") and datetime.fromisoformat(p["due"]) <= now():
            queue(c, row["id"], "reminder", p["due"])


def perform(j, p):
    key, id, kind = j["key"], j["project"], j["kind"]
    if j["simulated"]:
        raise ConnectionError("Practice outage")
    if kind in svc.CONFIG:
        return svc.provision(kind, id, p)
    if kind == "folders":
        return svc.folders(id, p)
    if kind in ("calendar", "progress"):
        return svc.calendar(id, p)
    if kind == "invite":
        with connect() as c:
            token = c.execute(
                "select token from projects where id=%s", (id,)
            ).fetchone()["token"]
        receipt = svc.mail(
            key + token,
            p,
            "Your move-in checklist",
            f"Hi {p['contact']},\n\nOpen your checklist to share your move-in plans and confirm key collection. "
            f"Use sample information only.\n\nhttp://127.0.0.1:8261/#{token}\n\n{p['owner']}",
        )
        # Keep the tenant link out of job history.
        return {k: receipt[k] for k in ("message", "subject", "to")}
    if kind == "welcome":
        return svc.mail(key, p, "Welcome", p["welcome"])
    if kind == "team":
        return svc.mail(
            key,
            p,
            "Onboarding started",
            p["owner"] + " is setting up " + p["name"] + ".",
            True,
        )
    if kind == "reminder" and (not missing(p) or p["phase"] != "Active"):
        return {"skipped": True}
    if kind == "handoff" and not complete(p):
        return {"skipped": True}
    out, execution = svc.run_flow(kind, key, {**p, "pending": missing(p)})
    if kind == "plan":
        if len(out["tasks"]) != len(p["plan"]["tasks"]) or not out["welcome"]:
            raise ValueError("Incomplete plan")
        return {**out, "execution": execution, "brief": svc.brief(p)}
    with connect() as c:
        # Serialize a final check with portal edits before delivering a reminder.
        row = c.execute(
            "select body from projects where id=%s for update", (id,)
        ).fetchone()["body"]
        if kind == "reminder":
            if missing(row) != missing(p) or row["phase"] != "Active":
                return {"skipped": True}
            if not out["send"]:
                raise ValueError("Reminder draft missing for outstanding items")
        if kind == "handoff" and not complete(row):
            return {"skipped": True}
        return {
            **svc.mail(
                key,
                p,
                ("Move-in ready" if p.get("template") == "movein" else "Kickoff ready")
                if kind == "handoff"
                else "Pending items",
                out["body"],
                kind == "handoff",
            ),
            "execution": execution,
        }


def commit(c, j, result):
    id, kind = j["project"], j["kind"]
    with edit(c, id) as p:
        if kind == "plan":
            p.update(
                phase="Review",
                brief=result["brief"],
                welcome=result["welcome"],
                folders=result["folders"],
                tasks=[{**t, "done": False} for t in result["tasks"]],
            )
            log(c, id, "Plan ready for review")
        elif kind == "folders":
            queue(c, id, "calendar")
        elif kind == "calendar":
            queue(c, id, "welcome")
        elif kind == "welcome":
            queue(c, id, "team")
        elif kind == "team":
            p.update(phase="Active", due=(now() + timedelta(days=2)).isoformat())
            log(c, id, "Workspace provisioned")
        elif kind == "reminder" and p["phase"] == "Active":
            if result.get("skipped") and missing(p):
                # A late confirmation invalidated the draft. Use a fresh job key
                # for the remaining items and let the scheduler deduplicate it.
                p["due"] = now().isoformat()
                queue(c, id, "reminder", p["due"])
            else:
                p["due"] = (
                    (now() + timedelta(days=2)).isoformat() if missing(p) else None
                )
        elif kind == "handoff" and not result.get("skipped"):
            p.update(phase="Ready", due=None)
        log(
            c,
            id,
            kind.capitalize() + (" skipped" if result.get("skipped") else " completed"),
        )
    c.execute(
        "update jobs set state='done',receipt=%s,error=null,updated=now() where id=%s",
        (Jsonb(result), j["id"]),
    )


def step():
    with connect() as c:
        j = c.execute("""select * from jobs where state in ('queued','running')
            and next_at<=now() order by id for update skip locked limit 1""").fetchone()
        if not j:
            return False
        if j["state"] == "running" and j["kind"] in svc.CONFIG:
            reason = (
                "Interrupted cloud request. Check the original sandbox before retrying."
            )
            c.execute(
                "update jobs set state='failed',error=%s,updated=now() where id=%s",
                (reason, j["id"]),
            )
            log(c, j["project"], j["kind"] + " · " + reason)
            return True
        j = c.execute(
            """update jobs set state='running',attempt=attempt+1,
            next_at=now()+interval '100 seconds',updated=now()
            where id=%s returning *""",
            (j["id"],),
        ).fetchone()
        p = c.execute(
            "select body from projects where id=%s", (j["project"],)
        ).fetchone()["body"]
    try:
        result = perform(j, p)
        with connect() as c:
            commit(c, j, result)
    except Exception as exc:  # noqa: BLE001 - record all provider failures without logging payloads
        reason = (
            "Simulated interruption"
            if j["simulated"]
            else type(exc).__name__ + " · check service or credentials"
        )
        if j["kind"] in svc.CONFIG:
            reason = "Check the approved sandbox, destination and credentials before retrying."
        final = j["attempt"] >= 3 or j["kind"] in svc.CONFIG
        with connect() as c:
            c.execute(
                """update jobs set state=%s,error=%s,next_at=now()+%s * interval '1 second',updated=now() where id=%s""",
                (
                    "failed" if final else "queued",
                    reason,
                    2 ** min(j["attempt"], 5),
                    j["id"],
                ),
            )
            log(c, j["project"], f"{j['kind']} attempt {j['attempt']} · {reason}")
    return True


def worker(stop):
    with connect() as leader:
        leader.autocommit = True
        if not leader.execute("select pg_try_advisory_lock(826015) as ok").fetchone()[
            "ok"
        ]:
            return
        check = 0
        while not stop.is_set():
            try:
                if time.monotonic() > check:
                    with connect() as c:
                        schedule(c)
                    check = time.monotonic() + 20
                if not step():
                    stop.wait(0.7)
            except Exception:
                logging.getLogger(__name__).exception("Dispatcher interrupted")
                stop.wait(4)
