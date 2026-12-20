"""All DB mutations use an isolated schema. Provider contracts never contact cloud accounts."""

import json
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from backend import db, jobs, main, providers


@pytest.fixture
def apps(monkeypatch, tmp_path):
    schema = "test_" + uuid4().hex
    physical = db.connect

    def isolated():
        c = physical()
        c.execute("SET search_path TO " + schema)
        c.commit()
        return c

    with physical() as c:
        c.execute("CREATE SCHEMA " + schema)
    try:
        for mod in (main, jobs, providers, db):
            monkeypatch.setattr(mod, "connect", isolated)
        for mod in (main, providers):
            monkeypatch.setattr(mod, "DATA", tmp_path)
        monkeypatch.delenv("ONBOARD_CLOUD", raising=False)
        with isolated() as c:
            db.schema(c)
        main.defaults()
        headers = {"x-onboard": "local"}
        with (
            TestClient(main.admin, headers=headers) as a,
            TestClient(main.portal, headers=headers) as p,
        ):
            yield a, p
    finally:
        with physical() as c:
            c.execute("DROP SCHEMA " + schema + " CASCADE")


def data(**over):
    return dict(
        {
            "agency": "Forma Studio",
            "nonce": str(uuid4()),
            "name": "Moon",
            "contact": "Bea Cruz",
            "email": "bc@example.com",
            "template": "brand",
            "owner": "Sam Lee",
            "start": "2027-01-01",
        },
        **over,
    )


def board(a):
    return a.get("/api/dashboard").json()


def new(a):
    id = a.post("/api/projects", json=data()).json()["id"]
    return "/api/projects/" + id, "/api/portal/" + board(a)["projects"][0]["token"]


def intake():
    return {"goal": "Plan an identity", "audience": "Our team"}


def test_boundaries(apps):
    a, p = apps
    assert (
        a.post("/api/projects", json=data(email="bc@invalid.example")).status_code
        == 422
    )
    assert (
        a.post(
            "/api/projects", json=data(), headers={"Origin": "http://127.0.0.1:8261"}
        ).status_code
        == 403
    )
    assert (
        a.post("/api/projects", json=data(), headers={"x-onboard": "no"}).status_code
        == 403
    )
    path, url = new(a)
    assert p.get("/api/dashboard").status_code == 404
    assert p.post(path, json={"action": "approve"}).status_code in (404, 405)
    assert p.get(url + "Z").status_code == 404
    assert a.get(url).status_code == 404
    assert not {"token", "brief", "email", "plan"} & p.get(url).json().keys()
    for action in [
        "verify",
        "approve",
        "task",
        "finish",
        "cloud",
        "retry",
        "remind",
        "test",
        "return",
    ]:
        assert a.post(path, json={"action": action, "item": "Figma"}).status_code == 409
    assert not board(a)["jobs"]
    assert p.post(url, json={**intake(), "phase": "Ready"}).status_code == 422
    assert p.post(url + "/access", params={"item": "Figma"}).is_success
    assert a.post(path, json={"action": "verify", "item": "Figma"}).is_success
    assert p.post(url + "/access", params={"item": "Figma"}).status_code == 409


def test_asset_isolation(apps):
    a, p = apps
    path, url = new(a)
    other, _ = new(a)
    for pair in [
        ("bad.png", b"oops"),
        ("bad.exe", b"abc"),
        ("large.txt", b"x" * 5000001),
    ]:
        assert p.post(url + "/files", files={"file": pair}).status_code == 409
    files = {"file": ("../../ok.txt", b"sample")}
    assert p.post(url + "/files", files=files).is_success
    assert p.post(url + "/files", files=files).status_code == 409
    asset = p.get(url).json()["files"][0]
    assert "/" not in asset["name"]
    link = path.replace("projects", "files") + "/" + asset["id"]
    assert a.get(link).content == b"sample"
    assert (
        a.get(other.replace("projects", "files") + "/" + asset["id"]).status_code == 404
    )
    assert p.get(link).status_code == 404


def test_concurrent_submissions_and_revisions(apps, monkeypatch):
    a, p = apps
    spec = data()
    with ThreadPoolExecutor(4) as pool:
        assert all(
            pool.map(lambda _: a.post("/api/projects", json=spec).is_success, range(4))
        )
        assert len(board(a)["projects"]) == 1
        assert (
            a.post("/api/projects", json={**spec, "name": "Other"}).status_code == 409
        )
        url = "/api/portal/" + board(a)["projects"][0]["token"]
        statuses = list(
            pool.map(lambda _: p.post(url, json=intake()).status_code, range(4))
        )
        assert sorted(statuses) == [200, 409, 409, 409]
    assert len(board(a)["jobs"]) == 1
    monkeypatch.setattr(
        providers,
        "run_flow",
        lambda k, key, d: (
            {
                "welcome": "Hi",
                "tasks": [{"title": t, "days": 1} for t in d["plan"]["tasks"]],
                "folders": [],
            },
            "10",
        ),
    )
    monkeypatch.setattr(
        providers, "brief", lambda p: {"text": "brief", "model": "test"}
    )
    assert jobs.step()
    path = "/api/projects/" + spec["nonce"]
    assert a.post(path, json={"action": "return"}).is_success
    reopened = board(a)["projects"][0]
    assert reopened["revision"] == 1 and not reopened["tasks"]
    assert {"brief", "welcome", "folders"}.isdisjoint(reopened)
    assert p.post(url, json=intake()).status_code == 409
    assert p.get(url).json()["revision"] == 1
    assert p.post(
        url, json={**intake(), "revision": 1, "goal": "A new campaign"}
    ).is_success
    assert "brief" not in board(a)["projects"][0]
    assert jobs.step()
    assert len(board(a)["jobs"]) == 2
    assert not board(a)["projects"][0].get("due")
    payload = {"action": "approve", "brief": "Reviewed", "welcome": "Welcome"}
    assert a.post(path, json=payload).status_code == 409
    assert a.post(path, json={"action": "return", "revision": 0}).status_code == 409
    assert board(a)["projects"][0]["phase"] == "Review"
    payload["revision"] = 1
    with ThreadPoolExecutor(3) as pool:
        assert sorted(
            pool.map(lambda _: a.post(path, json=payload).status_code, range(3))
        ) == [200, 409, 409]
    assert jobs.step()
    assert [x["kind"] for x in board(a)["jobs"]].count("folders") == 1


def test_workspace_templates(apps):
    a, _ = apps
    spec = {"title": "Audit", "access": ["Tools"], "tasks": ["Inspect"]}
    assert a.post("/api/template?agency=Fieldwork", json=spec).is_success
    assert (
        a.post(
            "/api/template?agency=Fieldwork", json={**spec, "tasks": ["X", "X"]}
        ).status_code
        == 409
    )
    t = next(
        t
        for t in a.get("/api/dashboard?agency=Fieldwork").json()["templates"]
        if t["spec"] == spec
    )
    assert a.post("/api/projects", json=data(template=t["id"])).status_code == 409
    assert a.post(
        "/api/projects", json=data(template=t["id"], agency="Fieldwork")
    ).is_success
    assert not board(a)["projects"]


def test_reminder_dedupe_and_late_confirmation(apps, monkeypatch):
    a, p = apps
    path, url = new(a)
    with db.connect() as c:
        with db.edit(c, path.split("/")[-1]) as project:
            project.update(phase="Active", due="2020-01-01T00:00:00+00:00")
        jobs.schedule(c)
        jobs.schedule(c)
    assert len(board(a)["jobs"]) == 1

    def late(kind, key, project):
        assert "Figma" in project["pending"]
        p.post(url + "/access", params={"item": "Figma"}).raise_for_status()
        return {"send": True, "body": "stale"}, "11"

    monkeypatch.setattr(providers, "run_flow", late)
    monkeypatch.setattr(providers, "mail", lambda *args: pytest.fail("Stale reminder"))
    assert jobs.step()
    replacement, original = board(a)["jobs"]
    assert original["receipt"]["skipped"] and original["state"] == "done"
    assert replacement["state"] == "queued" and replacement["key"] != original["key"]


def test_reclaim_expired_job(apps):
    a, _ = apps
    path, _ = new(a)
    with db.connect() as c:
        db.queue(c, path.split("/")[-1], "folders", "", True)
        c.execute(
            "update jobs set state='running',attempt=2,next_at=now()-interval '2 seconds'"
        )
    assert jobs.step()
    j = board(a)["jobs"][0]
    assert j["state"] == "failed" and j["attempt"] == 3
    assert a.post(path, json={"action": "retry", "job": j["id"]}).is_success
    assert a.post(path, json={"action": "retry", "job": j["id"]}).status_code == 409


def test_model_fallback(monkeypatch):
    def fail(*args, **kwargs):
        raise httpx.ReadTimeout("offline")

    monkeypatch.setattr(httpx, "post", fail)
    result = providers.brief({**intake(), "name": "Demo"})
    assert result["model"] == "Intake fallback"
    assert intake()["goal"] in result["text"]


@pytest.mark.parametrize("name", ["Drive", "Slack", "ClickUp"])
def test_cloud_contract_and_replay(apps, monkeypatch, name):
    project = {
        "folders": ["Brief", "Assets", "Delivery"],
        "tasks": [{"title": "Launch"}],
    }
    with pytest.raises(PermissionError):
        providers.provision(name, "test", project)
    token, target = providers.CONFIG[name]
    monkeypatch.setenv("ONBOARD_CLOUD", "sandbox")
    monkeypatch.setenv("ONBOARD_" + token, "stand-in")
    monkeypatch.setenv("ONBOARD_" + target, "123")
    writes = []
    ids = {}

    def respond(req):
        assert req.headers["Authorization"] == (
            "stand-in" if name == "ClickUp" else "Bearer stand-in"
        )
        path = req.url.path
        if path.endswith("/auth.test"):
            return httpx.Response(200, json={"ok": True, "team_id": "123"})
        if path.endswith("/generateIds"):
            return httpx.Response(200, json={"ids": [str(len(ids) + 1)]})
        if req.method == "GET":
            if "/drive/" in path:
                item = ids.get(path.split("/")[-1])
                return httpx.Response(200 if item else 404, json=item or {})
            return httpx.Response(200, json={"tasks": [], "lists": []})
        payload = json.loads(req.content)
        writes.append(path)
        if name == "Slack":
            assert payload["is_private"] and path == "/api/conversations.create"
            return httpx.Response(200, json={"ok": True, "channel": {"id": "chan"}})
        if name == "Drive":
            assert payload["parents"] == (["123"] if not ids else ["1"])
            ids[payload["id"]] = payload
        return httpx.Response(200, json={"id": "456"})

    with db.connect() as c:
        providers.bind_target(c, "test", name, "123")
    for _ in range(2):
        providers.provision(name, "test", project, httpx.MockTransport(respond))
    assert len(writes) == {"Drive": 4, "Slack": 1, "ClickUp": 2}[name]
    if name == "ClickUp":
        assert writes == ["/api/v2/space/123/list", "/api/v2/list/456/task"]


def test_wrong_slack_team(apps, monkeypatch):
    for k, v in {
        "CLOUD": "sandbox",
        "SLACK_TOKEN": "test",
        "SLACK_TEAM": "expected",
    }.items():
        monkeypatch.setenv("ONBOARD_" + k, v)
    with db.connect() as c:
        providers.bind_target(c, "test", "Slack", "expected")
    with pytest.raises(PermissionError, match="Unexpected workspace"):
        providers.provision(
            "Slack",
            "test",
            {},
            httpx.MockTransport(
                lambda r: httpx.Response(200, json={"ok": True, "team_id": "other"})
            ),
        )


def test_board_reads_a_single_snapshot(apps, monkeypatch):
    a, _ = apps
    path, _ = new(a)
    real = main.connect

    def interleaved():
        c = real()
        execute = c.execute

        def read(query, *args, **kwargs):
            result = execute(query, *args, **kwargs)
            if "select * from projects where agency" in query:
                with real() as other:
                    other.execute(
                        "insert into projects(id,agency,token,body) select 'later',agency,'later-token',body from projects where id=%s",
                        (path.split("/")[-1],),
                    )
                    db.log(other, "later", "Created in second tab")
                    db.queue(other, "later", "plan")
            return result

        monkeypatch.setattr(c, "execute", read)
        return c

    monkeypatch.setattr(main, "connect", interleaved)
    d = board(a)
    seen = {row["id"] for row in d["projects"]}
    assert all(row["project"] in seen for row in d["events"] + d["jobs"])
    monkeypatch.setattr(main, "connect", real)
    assert len(board(a)["projects"]) == 2


def test_unique_visible_templates(apps):
    a, _ = apps

    def create(title, agency="Fieldwork"):
        return a.post(
            "/api/template",
            params={"agency": agency},
            json={"title": title, "access": ["Figma"], "tasks": ["Check"]},
        ).status_code

    assert create("  Store LAUNCH ") == 409
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(create, ["Editorial", "  EDITORIAL "])) == [200, 409]
    assert create("Editorial", "Forma Studio") == 200


def test_changed_reminder_recomputes_and_sends_once(apps, monkeypatch):
    a, p = apps
    path, url = new(a)
    with db.connect() as c:
        with db.edit(c, path.split("/")[-1]) as project:
            project.update(phase="Active", due="2020-01-01T00:00:00+00:00")
        jobs.schedule(c)
    delivered = []

    def plan(kind, key, project):
        if "Figma" in project["pending"]:
            p.post(url + "/access", params={"item": "Figma"}).raise_for_status()
        return {"send": True, "body": ",".join(project["pending"])}, "12"

    monkeypatch.setattr(providers, "run_flow", plan)

    def capture(key, project, subject, body, team):
        delivered.append(body)
        return {"body": body}

    monkeypatch.setattr(providers, "mail", capture)
    assert jobs.step()
    with db.connect() as c:
        jobs.schedule(c)
    assert jobs.step() and not jobs.step()
    assert delivered == ["Google Drive,Brand assets"]
    with db.connect() as c:
        jobs.schedule(c)
    assert not jobs.step()


def test_replayed_mail_reads_actual_capture(monkeypatch):
    def get(url, **kwargs):
        data = (
            {
                "messages": [
                    {
                        "ID": "record",
                        "Subject": "Pending items · Moon ["
                        + kwargs["params"]["query"].split('"')[1]
                        + "]",
                    }
                ]
            }
            if url.endswith("/search")
            else {"To": [{"Address": "bc@example.com"}], "Text": "Earlier request\r\n"}
        )
        return httpx.Response(200, request=httpx.Request("GET", url), json=data)

    monkeypatch.setattr(providers.httpx, "get", get)
    monkeypatch.setattr(
        providers.smtplib, "SMTP", lambda *a, **kw: pytest.fail("duplicate mail")
    )
    result = providers.mail("existing", data(), "Pending items", "Changed request")
    assert result["body"] == "Earlier request" and result["message"] == "record"


@pytest.mark.parametrize("scenario", ["expired", "changed", "stale-tab"])
def test_cloud_manual_recovery_and_destination(apps, monkeypatch, scenario):
    a, _ = apps
    path, _ = new(a)
    with db.connect() as c, db.edit(c, path.split("/")[-1]) as project:
        project.update(phase="Active", due=None)
    for k, v in {
        "CLOUD": "sandbox",
        "SLACK_TOKEN": "stand-in",
        "SLACK_TEAM": "original",
    }.items():
        monkeypatch.setenv("ONBOARD_" + k, v)
    body = {"action": "cloud", "item": "Slack", "target": "original"}
    if scenario == "stale-tab":
        monkeypatch.setenv("ONBOARD_SLACK_TEAM", "different")
        assert a.post(path, json=body).status_code == 409
        assert not board(a)["jobs"]
        return
    assert a.post(path, json=body).is_success
    if scenario == "expired":
        with db.connect() as c:
            c.execute(
                "update jobs set state='running',attempt=1,next_at=now()-interval '2 seconds'"
            )
    else:
        monkeypatch.setenv("ONBOARD_SLACK_TEAM", "different")
    with monkeypatch.context() as m:
        m.setattr(
            providers.httpx,
            "Client",
            lambda *args, **kwargs: pytest.fail("Unexpected provider call"),
        )
        assert jobs.step() and not jobs.step()
    j = board(a)["jobs"][0]
    assert j["state"] == "failed" and j["attempt"] == 1
    retry = {"action": "retry", "job": j["id"]}
    assert a.post(path, json=retry).status_code == 409
    retry["target"] = "original"
    if scenario == "changed":
        assert a.post(path, json=retry).status_code == 409
        monkeypatch.setenv("ONBOARD_SLACK_TEAM", "original")
    assert a.post(path, json=retry).is_success
    assert board(a)["jobs"][0]["state"] == "queued"


def test_leadflow_conversion(apps, monkeypatch):
    a, portal = apps
    url = "/api/integrations/leadflow"
    request = dict(
        stage="Won",
        reference="LEAD-002-EG",
        tenant="Eli Garcia",
        home="The Grove Loft",
        agent="Alex Tan",
        email="eli@example.com",
        start="2026-12-21",
    )
    project = "lf-lead-002-eg"
    assert a.post("/api/projects", json=data(nonce=project)).status_code == 409
    for patch in (
        {"stage": "Closed"},
        {"email": "eli@invalid.example"},
        {"extra": True},
        {"agent": "Unknown"},
    ):
        assert a.post(url, json={**request, **patch}).status_code in (409, 422)
    assert portal.post(url, json=request).status_code in (404, 405)

    def convert(_):
        return a.post(url, json=request).json()

    with ThreadPoolExecutor(5) as pool:
        responses = list(pool.map(convert, range(5)))
    assert responses == [{"id": project, "reference": request["reference"]}] * 5
    assert a.post(url, json={**request, "home": "Different"}).status_code == 409

    def leasing():
        return a.get("/api/dashboard", params={"agency": "Leasing desk"}).json()

    (p,) = leasing()["projects"]
    assert (
        p["owner"] == "Alex Tan"
        and p["template"] == "movein"
        and not board(a)["projects"]
    )
    mail = []

    def capture(key, p, subject, body):
        mail.append(body)
        return dict(body=body, message="1", subject=subject, to=p["email"])

    monkeypatch.setattr(providers, "mail", capture)
    jobs.step()
    assert len(mail) == 1 and p["token"] in mail[0]
    assert p["token"] not in str(leasing()["jobs"])
    status = a.get(url + "/" + project).json()
    assert status == dict(
        reference=request["reference"],
        phase="Intake",
        invite="done",
        completed=0,
        total=3,
        pending=3,
    )
    assert portal.post("/api/portal/" + p["token"], json=intake()).is_success
    convert(0)
    assert a.get(url + "/" + project).json()["phase"] == "Planning"
    assert len([j for j in leasing()["jobs"] if j["kind"] == "invite"]) == 1
