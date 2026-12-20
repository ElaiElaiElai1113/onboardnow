import re
import secrets
from datetime import date
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import jobs, providers
from .db import DATA, ROOT, Jsonb, connect, edit, log, queue

LEASING = "Leasing desk"
AGENTS = ["Maris Co", "Alex Tan", "Luis Reyes"]
AGENCIES = ["Forma Studio", "Fieldwork", LEASING]
OWNERS = ["Lea Flores", "Sam Lee", "Mika Santos"]
BASE = [
    (
        "commerce",
        "Store launch",
        ["Shopify", "Google Analytics", "Meta Ads"],
        ["Audit storefront", "Connect analytics", "Review launch checklist"],
    ),
    (
        "brand",
        "Brand identity",
        ["Google Drive", "Figma"],
        ["Review brand assets", "Prepare moodboard", "Schedule design review"],
    ),
    (
        "web",
        "Website build",
        ["Domain provider", "Google Analytics", "CMS"],
        ["Confirm sitemap", "Review content", "Prepare staging site"],
    ),
    (
        "growth",
        "Growth marketing",
        ["Google Ads", "Meta Ads"],
        ["Check tracking", "Plan first campaign", "Review creative"],
    ),
]


def defaults():
    with connect() as c:
        c.execute(
            "insert into templates values('movein',%s,%s) on conflict do nothing",
            (
                LEASING,
                Jsonb(
                    {
                        "title": "Tenant move-in",
                        "access": ["Lease terms", "Key collection"],
                        "tasks": [
                            "Review lease details",
                            "Schedule walkthrough",
                            "Prepare key handover",
                        ],
                    }
                ),
            ),
        )
        for i, title, access, tasks in BASE:
            c.execute(
                "insert into templates values(%s,'*',%s) on conflict do nothing",
                (i, Jsonb({"title": title, "access": access, "tasks": tasks})),
            )


def make(port):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
    )

    @app.middleware("http")
    async def same_origin(req: Request, call_next):
        if req.method not in ("GET", "HEAD") and (
            req.headers.get("x-onboard") != "local"
            or req.headers.get("origin")
            not in (None, f"http://127.0.0.1:{port}", f"http://localhost:{port}")
        ):
            return JSONResponse({"detail": "Use the local app."}, 403)
        if int(req.headers.get("content-length", "0")) > 5400000:
            return JSONResponse({"detail": "Keep files under 5 MB."}, 413)
        r = await call_next(req)
        r.headers["Referrer-Policy"] = "no-referrer"
        r.headers["X-Content-Type-Options"] = "nosniff"
        r.headers["Cache-Control"] = "no-store"
        return r

    @app.exception_handler(LookupError)
    async def notfound(req, exc):
        return JSONResponse({"detail": "Unknown project or link."}, 404)

    return app


admin, portal = make(8260), make(8261)
Short = Annotated[str, Field(min_length=1, max_length=70, pattern=r"^[^\r\n]+$")]


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Template(Form):
    title: Short
    access: list[Short] = Field(min_length=1, max_length=6)
    tasks: list[Short] = Field(min_length=1, max_length=8)


class Client(Form):
    name: Short
    contact: Short
    email: str = Field(pattern=r"^[A-Za-z0-9_.+-]{1,60}@example\.com$")
    agency: Short
    owner: Short
    template: Short
    start: date
    nonce: str = Field(pattern=r"^[a-z0-9-]{10,45}$")


class Intake(Form):
    revision: int = Field(0, ge=0)
    goal: str = Field(min_length=8, max_length=600)
    audience: str = Field(min_length=3, max_length=200)
    website: str = Field(max_length=120, default="")


class Change(Form):
    revision: int = Field(0, ge=0)
    action: Literal[
        "approve",
        "verify",
        "task",
        "remind",
        "finish",
        "test",
        "retry",
        "cloud",
        "return",
    ]
    item: str = Field(default="", max_length=70)
    brief: str = Field(default="", max_length=1600)
    welcome: str = Field(default="", max_length=2000)
    job: int = 0
    target: str = Field(default="", max_length=512)


def require(
    condition,
    msg="That step is no longer available. Refresh to see the latest progress.",
):
    if not condition:
        raise HTTPException(409, msg)


@admin.get("/api/dashboard")
def dashboard(agency: str = AGENCIES[0]):
    require(agency in AGENCIES)
    with connect() as c:
        # All job and event references must resolve within the same dashboard.
        c.execute("set transaction isolation level repeatable read, read only")
        projects = c.execute(
            "select * from projects where agency=%s order by created desc", (agency,)
        ).fetchall()
        return {
            "agencies": AGENCIES,
            "owners": AGENTS if agency == LEASING else OWNERS,
            "agency": agency,
            "templates": c.execute(
                "select * from templates where agency=%s or (agency='*' and %s!='Leasing desk') order by id",
                (agency, agency),
            ).fetchall(),
            "projects": [
                {
                    **r["body"],
                    "token": r["token"],
                    "id": r["id"],
                    "updated": r["updated"],
                    "pending": jobs.missing(r["body"]),
                    "complete": bool(jobs.complete(r["body"])),
                }
                for r in projects
            ],
            "events": c.execute(
                "select e.* from events e join projects p on p.id=e.project where p.agency=%s order by e.id desc limit 350",
                (agency,),
            ).fetchall(),
            "jobs": c.execute(
                "select j.* from jobs j join projects p on p.id=j.project where p.agency=%s order by j.id desc",
                (agency,),
            ).fetchall(),
            "cloud": {n: providers.enabled(n) for n in providers.CONFIG},
            "targets": {
                n: providers.destination(n)
                for n in providers.CONFIG
                if providers.enabled(n)
            },
            "inbox": providers.INBOX,
        }


@admin.get("/api/services")
def health():
    return providers.health()


@admin.post("/api/template")
def template(data: Template, agency: str):
    require(
        agency in AGENCIES
        and agency != LEASING
        and len(set(data.access)) == len(data.access)
        and len(set(data.tasks)) == len(data.tasks),
        "Remove duplicate items.",
    )
    with connect() as c:
        # Serialize title checks within a workspace, including built-in names.
        c.execute("select pg_advisory_xact_lock(826016,%s)", (AGENCIES.index(agency),))
        names = c.execute(
            "select spec->>'title' as title from templates where agency in ('*',%s)",
            (agency,),
        )
        require(
            all(
                row["title"].strip().casefold() != data.title.casefold()
                for row in names
            ),
            "Choose a unique template name in this workspace.",
        )
        c.execute(
            "insert into templates values(%s,%s,%s)",
            (secrets.token_hex(6), agency, Jsonb(data.model_dump())),
        )
    return {"ok": True}


@admin.post("/api/projects")
def create(data: Client):
    require(
        not data.nonce.startswith("lf-") and data.agency != LEASING,
        "Use LeadFlow to start a move-in.",
    )
    return create_project(data)


class Conversion(Form):
    reference: str = Field(pattern=r"^LEAD-[0-9]{3,9}-[A-Z]{2}$")
    tenant: Short
    email: str = Field(pattern=r"^[A-Za-z0-9_.+-]{1,60}@example\.com$")
    home: Short
    agent: Short
    start: date
    stage: Literal["Won"]


@admin.post("/api/integrations/leadflow")
def convert(data: Conversion):
    require(
        len(data.tenant) + len(data.home) <= 67, "Check the tenant and property names."
    )
    client = Client(
        name=f"{data.tenant} · {data.home}",
        contact=data.tenant,
        email=data.email,
        owner=data.agent,
        agency=LEASING,
        template="movein",
        start=data.start,
        nonce="lf-" + data.reference.lower(),
    )
    return {**create_project(client, data.reference), "reference": data.reference}


@admin.get("/api/integrations/leadflow/{project}")
def progress(project: str):
    with connect() as c:
        row = c.execute(
            """select body,state from projects p join jobs j on j.project=p.id
            where p.id=%s and p.agency=%s and j.kind='invite'""",
            (project, LEASING),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Unknown move-in.")
        p = row["body"]
        return {
            "reference": p["reference"],
            "phase": p["phase"],
            "invite": row["state"],
            "completed": sum(t["done"] for t in p["tasks"]),
            "total": len(p["plan"]["tasks"]),
            "pending": len(jobs.missing(p)),
        }


def create_project(data: Client, reference: str | None = None):
    require(
        data.agency in AGENCIES
        and data.owner in (AGENTS if reference else OWNERS)
        and 2020 <= data.start.year <= 2100,
        "Check agency, owner and start date.",
    )
    with connect() as c:
        spec = c.execute(
            "select spec from templates where id=%s and agency in ('*',%s)",
            (data.template, data.agency),
        ).fetchone()
        require(spec, "Choose a template.")
        plan = spec["spec"]
        id = data.nonce
        p = {
            **data.model_dump(mode="json", exclude={"nonce"}),
            "phase": "Intake",
            "plan": plan,
            "tasks": [],
            "files": [],
            "access": dict.fromkeys(plan["access"], "Requested"),
        }
        if reference:
            p["reference"] = reference
        created = c.execute(
            "insert into projects values(%s,%s,%s,%s) on conflict(id) do nothing returning id",
            (id, data.agency, secrets.token_urlsafe(28), Jsonb(p)),
        ).fetchone()
        if created:
            log(c, id, "Client portal created")
            if reference:
                log(c, id, "Won in LeadFlow · " + reference)
                queue(c, id, "invite")
        else:
            old = c.execute("select body from projects where id=%s", (id,)).fetchone()[
                "body"
            ]
            require(
                old.get("reference") == reference
                and all(old[k] == p[k] for k in data.model_dump(exclude={"nonce"})),
                "Start a new client form.",
            )
        return {"id": id}


def by_token(c, token):
    r = c.execute("select id,body from projects where token=%s", (token,)).fetchone()
    if not r:
        raise HTTPException(404, "Portal link not found.")
    return r


@portal.get("/api/portal/{token}")
def info(token: str):
    with connect() as c:
        p = by_token(c, token)["body"]
        return {
            k: p.get(k)
            for k in (
                "template",
                "agency",
                "contact",
                "name",
                "phase",
                "start",
                "access",
                "files",
                "owner",
                "goal",
                "audience",
                "website",
                "revision",
            )
        }


@portal.post("/api/portal/{token}")
def submit(token: str, data: Intake):
    with connect() as c:
        id = by_token(c, token)["id"]
        with edit(c, id) as p:
            require(p["phase"] == "Intake" and data.revision == p.get("revision", 0))
            p.update(data.model_dump(), phase="Planning")
            log(c, id, "Intake submitted")
            queue(c, id, "plan", str(p.get("revision", 0)))
    return {"ok": True}


@portal.post("/api/portal/{token}/access")
def confirm(token: str, item: str):
    with connect() as c:
        id = by_token(c, token)["id"]
        with edit(c, id) as p:
            require(p["phase"] != "Ready" and p["access"].get(item) == "Requested")
            p["access"][item] = "In review"
            log(c, id, item + " submitted for verification")
    return {"ok": True}


@portal.post("/api/portal/{token}/files")
def upload(token: str, file: UploadFile):
    name = re.sub(r"[^\w. -]", "_", file.filename or "")[:85].strip(". ")
    data = file.file.read(5000001)
    ext = name.split(".")[-1].lower()
    magic = {
        "jpg": b"\xff\xd8",
        "jpeg": b"\xff\xd8",
        "pdf": b"%PDF-",
        "png": b"\x89PNG",
        "txt": b"",
    }
    require(
        "." in name
        and 0 < len(data) <= 5000000
        and ext in magic
        and data.startswith(magic[ext]),
        "Choose a PDF, PNG, JPEG or TXT file under 5 MB.",
    )
    with connect() as c:
        id = by_token(c, token)["id"]
        with edit(c, id) as p:
            require(
                p["phase"] != "Ready" and len(p["files"]) < 8,
                "This portal is closed or has eight files.",
            )
            require(
                not any(x["name"].lower() == name.lower() for x in p["files"]),
                "That filename is already in use.",
            )
            folder = DATA / "clients" / id / "02 Client files"
            folder.mkdir(exist_ok=True, parents=True)
            key = secrets.token_hex(10)
            (folder / key).write_bytes(data)
            p["files"].append({"id": key, "name": name, "size": len(data)})
            log(c, id, "Received " + name)
    return {"ok": True}


@admin.get("/api/files/{id}/{key}")
def download(id: str, key: str):
    with connect() as c:
        r = c.execute("select body from projects where id=%s", (id,)).fetchone()
        if r:
            for f in r["body"]["files"]:
                if f["id"] == key:
                    return FileResponse(
                        DATA / "clients" / id / "02 Client files" / key,
                        media_type="application/octet-stream",
                        filename=f["name"],
                    )
    raise HTTPException(404, "Unknown file")


@admin.post("/api/projects/{id}")
def action(id: str, data: Change):
    a = data.action
    with connect() as c, edit(c, id) as p:
        phase = p["phase"]
        if a in ("approve", "return"):
            require(
                data.revision == p.get("revision", 0),
                "The client revised this brief. Review the current version.",
            )
        if a == "approve":
            require(phase == "Review" and data.brief and data.welcome)
            p["brief"]["text"] = data.brief
            p.update(phase="Setup", welcome=data.welcome)
            queue(c, id, "folders")
            message = "Brief and welcome approved"
        elif a == "return":
            require(phase == "Review")
            for obsolete in ("brief", "welcome", "folders"):
                p.pop(obsolete, None)
            p.update(phase="Intake", tasks=[], revision=p.get("revision", 0) + 1)
            message = "Intake reopened for revisions"
        elif a == "verify":
            require(p["access"].get(data.item) == "In review")
            p["access"][data.item] = "Verified"
            message = data.item + (
                " verified" if p["template"] == "movein" else " access verified"
            )
        elif a == "task":
            require(
                phase == "Active"
                and re.fullmatch("[0-7]", data.item)
                and int(data.item) < len(p["tasks"])
            )
            t = p["tasks"][int(data.item)]
            require(not t["done"])
            t["done"] = True
            message = "Completed " + t["title"]
            queue(c, id, "progress", data.item)
        elif a == "remind":
            require(phase == "Active" and jobs.missing(p))
            queue(c, id, "reminder", p["due"])
            message = "Reminder queued"
        elif a == "finish":
            require(jobs.complete(p))
            require(
                not c.execute(
                    "select 1 from jobs where project=%s and kind in ('progress','handoff') and state!='done'",
                    (id,),
                ).fetchone(),
                "Wait for calendar or handoff processing, or retry the failed step.",
            )
            queue(c, id, "handoff")
            message = (
                "Move-in handoff queued"
                if p["template"] == "movein"
                else "Kickoff handoff queued"
            )
        elif a == "test":
            require(
                phase == "Active"
                and not c.execute(
                    "select 1 from jobs where project=%s and kind in ('progress','handoff') and state!='done'",
                    (id,),
                ).fetchone()
            )
            queue(c, id, "progress", secrets.token_hex(4), True)
            message = "Testing calendar recovery"
        elif a == "retry":
            r = c.execute(
                """update jobs set state='queued',simulated=false,attempt=0,next_at=now(),error=null
                where id=%s and project=%s and state='failed' returning kind""",
                (data.job, id),
            ).fetchone()
            require(r)
            if r["kind"] in providers.CONFIG:
                require(
                    data.target
                    and providers.destination(r["kind"]) == data.target
                    and providers.approved_target(c, id, r["kind"]) == data.target,
                    "Reconcile the original sandbox and confirm its destination before retrying.",
                )
            message = "Retrying " + r["kind"]
        elif a == "cloud":
            require(
                phase in ("Active", "Ready")
                and data.item in providers.CONFIG
                and providers.enabled(data.item),
                "Sandbox is not configured.",
            )
            require(
                data.target and data.target == providers.destination(data.item),
                "The sandbox destination changed. Refresh before confirming.",
            )
            require(
                not c.execute(
                    "select 1 from jobs where project=%s and kind=%s", (id, data.item)
                ).fetchone(),
                "Already requested. Inspect the existing job.",
            )
            providers.bind_target(c, id, data.item, data.target)
            queue(c, id, data.item)
            message = data.item + " sandbox requested"
        log(c, id, message)
        return {"message": message}


for app in (admin, portal):
    app.mount("/", StaticFiles(directory=ROOT / "dist", html=True, check_dir=False))
