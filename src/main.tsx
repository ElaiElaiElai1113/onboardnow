import { useEffect, useState, useRef, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource-variable/inter";
import {
  LayoutGrid,
  Users,
  ClipboardCheck,
  Workflow,
  PanelsTopLeft,
  Plug,
  Plus,
  ArrowUpRight,
  ArrowLeft,
  ArrowRight,
  ChevronDown,
  ChevronRight,
  Menu,
  X,
  Check,
  Search,
  Inbox,
  CalendarDays,
  Circle,
  FileText,
  Upload,
  ArrowDownToLine,
  Sparkles,
  Mail,
  TriangleAlert,
  Building2,
  Clock3,
  RotateCcw,
  ExternalLink,
  Layers,
  CircleCheck,
  Flower,
  Orbit,
  Sun,
  Leaf,
  Shapes,
  Moon,
  Boxes,
  Waves,
  Mountain,
  type LucideIcon,
} from "lucide-react";
import "./style.css";

type Spec = { title: string; tasks: string[]; access: string[] };
type Client = {
  template: string;
  reference?: string;
  revision?: number;
  id: string;
  name: string;
  token: string;
  contact: string;
  owner: string;
  agency: string;
  start: string;
  phase: string;
  plan: Spec;
  email: string;
  files: { name: string; size: number; id: string }[];
  access: Record<string, string>;
  goal: string;
  audience: string;
  website: string;
  brief?: { model: string; text: string };
  welcome: string;
  tasks: { title: string; done: boolean; days: number }[];
  pending: string[];
  complete: boolean;
  due: string;
};
type Job = {
  project: string;
  id: number;
  kind: string;
  state: string;
  error: string;
  updated: string;
  attempt: number;
  receipt?: Record<string, unknown>;
};
type Board = {
  agencies: string[];
  agency: string;
  owners: string[];
  projects: Client[];
  templates: { id: string; spec: Spec }[];
  events: { project: string; id: number; label: string; at: string }[];
  jobs: Job[];
  cloud: Record<string, boolean>;
  targets: Record<string, string>;
  inbox: string;
};
const portal = location.port === "8261";
const token = location.hash.slice(1);
if (portal) window.addEventListener("hashchange", () => location.reload());
const enc = encodeURIComponent;
const date = (s: string, days = 0) => {
  let d = new Date(s.length === 10 ? s + "T12:00" : s);
  d.setDate(d.getDate() + days);
  return d.toLocaleDateString("en-US", { month: "short", day: "numeric" });
};
const today = () => new Date().toLocaleDateString("sv-SE");
const initials = (s: string) =>
  s
    .split(" ")
    .map((v) => v[0])
    .join("")
    .slice(0, 2);
const stamp = (s: string) =>
  date(s) +
  " · " +
  new Date(s).toLocaleTimeString("en-US", {
    hour: "numeric",
    minute: "2-digit",
  });
const tabs: [string, LucideIcon][] = [
  ["Overview", LayoutGrid],
  ["Clients", Users],
  ["Approvals", ClipboardCheck],
  ["Workflow runs", Workflow],
  ["Templates", PanelsTopLeft],
  ["Integrations", Plug],
];
async function api(path: string, data?: unknown) {
  const file = data instanceof FormData;
  const r = await fetch(
    "/api/" + path,
    data
      ? {
          method: "POST",
          headers: {
            "X-Onboard": "local",
            ...(!file ? { "Content-Type": "application/json" } : {}),
          },
          body: file ? data : JSON.stringify(data),
        }
      : {},
  );
  if (!r.ok) {
    const m = (await r.json().catch(() => ({}))).detail;
    throw Error(
      typeof m === "string" ? m : "Check the required fields and try again.",
    );
  }
  return r.json();
}
function Logo() {
  return (
    <strong className="logo">
      <img src="/mark.svg" alt="" />
      OnboardNow
    </strong>
  );
}
function Tile({ p }: { p: Client }) {
  const icons = [
    Leaf,
    Waves,
    Shapes,
    Mountain,
    Sun,
    Layers,
    Moon,
    Flower,
    Orbit,
  ];
  const n = p.id.startsWith("forma-sample-")
    ? Number(p.id.slice(-1)) % 9
    : p.name.charCodeAt(0) % 9;
  const Icon = icons[n] || Boxes;
  return (
    <span className={"tile tile" + n}>
      <Icon size={21} strokeWidth={2.4} />
    </span>
  );
}
function Badge({ value }: { value: string }) {
  return <span className={"badge " + value.split(" ")[0]}>{value}</span>;
}
function Title({
  title,
  sub,
  children,
}: {
  title: string;
  sub?: string;
  children?: ReactNode;
}) {
  return (
    <div className="title">
      <div>
        <h1>{title}</h1>
        {sub && <p>{sub}</p>}
      </div>
      <div className="line wrap">{children}</div>
    </div>
  );
}
function Card({
  name,
  action,
  children,
  cls = "",
}: {
  name: string;
  action?: ReactNode;
  children: ReactNode;
  cls?: string;
}) {
  return (
    <section className={"card " + cls}>
      <header>
        <h2>{name}</h2>
        {action}
      </header>
      {children}
    </section>
  );
}
function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="empty">
      <Inbox />
      {children}
    </div>
  );
}
function Modal({
  name,
  close,
  children,
}: {
  name: string;
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog ref={ref} onCancel={close} aria-label={name}>
      <header>
        <h2>{name}</h2>
        <button className="icon" aria-label="Close" onClick={close}>
          <X />
        </button>
      </header>
      {children}
    </dialog>
  );
}
function useData<T>(path: string) {
  const [state, set] = useState<{ path: string; data: T }>(),
    [err, error] = useState(""),
    [busy, lock] = useState(false),
    [msg, say] = useState("");
  const seq = useRef(0);
  const generation = useRef(0);
  const pending = useRef(false);
  async function load() {
    pending.current = true;
    const id = ++seq.current;
    try {
      const data = await api(path);
      if (id === seq.current) {
        set({ path, data });
        error("");
      }
    } catch (e) {
      if (id === seq.current) error((e as Error).message);
    } finally {
      if (id === seq.current) pending.current = false;
    }
  }
  useEffect(() => {
    load();
    // Never discard a slow response just because the next poll is due.
    const t = setInterval(() => {
      if (!pending.current) void load();
    }, 2400);
    return () => {
      clearInterval(t);
      generation.current++;
      seq.current++;
    };
  }, [path]);
  useEffect(() => {
    if (msg) {
      const t = setTimeout(() => say(""), 4500);
      return () => clearTimeout(t);
    }
  }, [msg]);
  async function send(
    url: string,
    body: unknown,
    next?: (result: any) => void,
  ) {
    if (busy) return;
    lock(true);
    const view = generation.current;
    say("");
    try {
      const result = await api(url, body);
      if (view !== generation.current) return;
      await load();
      if (view !== generation.current) return;
      next?.(result);
      say(result.message || "Saved successfully");
    } catch (e) {
      if (view === generation.current) say("Error · " + (e as Error).message);
    } finally {
      lock(false);
    }
  }
  const notice = (
    <>
      {err && (
        <button className="toast error" onClick={load}>
          {err} · Retry
        </button>
      )}
      {msg && (
        <button
          role="status"
          className={"toast " + (msg.startsWith("Error") ? "error" : "")}
          onClick={() => say("")}
        >
          {msg}
          <X size={15} />
        </button>
      )}
    </>
  );
  return {
    data: state?.path === path ? state.data : undefined,
    busy,
    send,
    notice,
    msg,
  };
}
function App() {
  const linked = /^#lf-lead-\d{3,9}-[a-z]{2}$/.test(location.hash);
  const [agency, change] = useState(linked ? "Leasing desk" : "Forma Studio"),
    [page, go] = useState(linked ? location.hash.slice(1) : "Overview"),
    [menu, toggle] = useState(false),
    [modal, open] = useState(""),
    [query, search] = useState(""),
    [filter, choose] = useState("All");
  const {
    data: d,
    busy,
    send,
    notice,
    msg,
  } = useData<Board>("dashboard?agency=" + enc(agency));
  function nav(name: string) {
    if (location.hash) history.replaceState(null, "", location.pathname);
    go(name);
    toggle(false);
    search("");
    choose("All");
    window.scrollTo(0, 0);
  }
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (e.key === "Escape") toggle(false);
    }
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, []);
  if (!d)
    return (
      <div className="center">
        <Logo />
        Opening workspace…{notice}
      </div>
    );
  const { projects, jobs, templates } = d;
  const reviews = projects.filter((p) => p.phase === "Review"),
    active = projects.filter((p) => p.phase === "Active"),
    ready = projects.filter((p) => p.phase === "Ready");
  const failed = jobs.filter((j) => j.state === "failed");
  const current = projects.find((p) => p.id === page);
  const client = (id: string) => projects.find((p) => p.id === id)!;
  const selected = current ? "Clients" : page;
  const leasing = agency === "Leasing desk";
  const add = leasing ? (
    <a
      className="primary"
      href="http://127.0.0.1:8193/leadflow#Pipeline"
      target="_blank"
      rel="noreferrer"
    >
      Open LeadFlow <ExternalLink />
    </a>
  ) : (
    <button className="primary" onClick={() => open("New client")}>
      <Plus />
      New client
    </button>
  );
  const list = (all: Client[]) =>
    all.length ? (
      <div>
        {all.map((p) => {
          const n =
              p.tasks.filter((t) => t.done).length +
              Object.values(p.access).filter((a) => a === "Verified").length +
              Number(!!p.files.length) +
              Number(p.phase !== "Intake") +
              Number(["Active", "Ready"].includes(p.phase)),
            max = p.plan.tasks.length + p.plan.access.length + 3;
          return (
            <button
              className="row client"
              data-project={p.id}
              key={p.id}
              onClick={() => nav(p.id)}
            >
              <span className="line">
                <Tile p={p} />
                <span>
                  <b>{p.name}</b>
                  <small>{p.plan.title}</small>
                </span>
              </span>
              <span>
                <Badge value={p.phase} />
              </span>
              <span className="bar">
                <progress value={n} max={max} />
                {Math.round((n / max) * 100)}%
              </span>
              <span className="line owner">
                <i>{initials(p.owner)}</i>
                {p.owner.split(" ")[0]}
              </span>
              <ChevronRight />
            </button>
          );
        })}
      </div>
    ) : (
      <Empty>No clients here yet.</Empty>
    );
  const act = (p: Client, action: string, extra = {}) =>
    send("projects/" + p.id, { action, revision: p.revision ?? 0, ...extra });
  const retry = (j: Job) => {
    const cloud = Object.hasOwn(d.cloud, j.kind);
    const target = d.targets?.[j.kind];
    if (
      cloud &&
      (!target ||
        !confirm(
          "Check " +
            j.kind +
            " sandbox " +
            target +
            " for existing resources before retrying. Retry this request?",
        ))
    )
      return;
    act(client(j.project), "retry", { job: j.id, target });
  };
  const attention = [
    ...failed.map((j) => [j.project, "Retry " + j.kind]),
    ...reviews.map((p) => [p.id, "Approve plan"]),
    ...projects.flatMap((p) =>
      Object.entries(p.access)
        .filter(([, v]) => v === "In review")
        .map(([k]) => [p.id, "Verify " + k]),
    ),
    ...active.filter((p) => p.complete).map((p) => [p.id, "Complete handoff"]),
    ...active
      .filter((p) => p.pending.length)
      .map((p) => [p.id, "Check missing items"]),
  ];
  const runs = (rows: Job[]) =>
    rows.length ? (
      rows.map((j) => (
        <details key={j.id}>
          <summary>
            <span>
              <b>
                {j.kind} · {client(j.project).name}
              </b>
              <small>
                {stamp(j.updated)} · Attempt {j.attempt}
              </small>
            </span>
            <Badge value={j.state} />
          </summary>
          {j.error && <p>{j.error}</p>}
          {j.state === "failed" && (
            <button
              disabled={
                busy || (Object.hasOwn(d.cloud, j.kind) && !d.targets?.[j.kind])
              }
              onClick={() => retry(j)}
            >
              <RotateCcw />
              Retry job
            </button>
          )}
          {j.receipt && <pre>{JSON.stringify(j.receipt, null, 2)}</pre>}
        </details>
      ))
    ) : (
      <Empty>No runs yet.</Empty>
    );
  return (
    <>
      <div className="mobile">
        <Logo />
        <button aria-label="Navigation" onClick={() => toggle(true)}>
          <Menu />
        </button>
      </div>
      {menu && <div className="scrim" onClick={() => toggle(false)} />}
      <aside className={menu ? "show" : ""}>
        <Logo />
        <label className="workspace">
          <Building2 />
          <select
            aria-label="Workspace"
            value={agency}
            onChange={(e) => {
              change(e.target.value);
              nav("Overview");
            }}
          >
            {d.agencies.map((a) => (
              <option key={a}>{a}</option>
            ))}
          </select>
          <ChevronDown />
        </label>
        <nav>
          {tabs.map(([name, Icon], i) => (
            <div key={name}>
              {(i === 0 || i === 4) && <h4>{i ? "Workspace" : "Menu"}</h4>}
              <button
                className={selected === name ? "chosen" : ""}
                onClick={() => nav(name)}
              >
                <Icon />
                {name}
                {i === 2 && !!reviews.length && <em>{reviews.length}</em>}
                {i === 3 && !!failed.length && <em>{failed.length}</em>}
              </button>
            </div>
          ))}
        </nav>
        <div className="bottom">
          <a href={d.inbox} target="_blank" rel="noreferrer">
            <Mail />
            Local inbox
            <ArrowUpRight />
          </a>
          <div className="line profile">
            <i>LF</i>
            <div>
              <b>Lea Flores</b>
              <small>Workspace admin</small>
            </div>
          </div>
        </div>
      </aside>
      <main>
        <div className="crumb">
          <span className="line">
            <Layers />
            {agency}
            <ChevronRight />
            {selected}
          </span>
          <span className="line local">Local demo</span>
        </div>
        {page === "Overview" && (
          <>
            <Title
              title="Onboarding overview"
              sub={new Date().toLocaleDateString("en-US", {
                weekday: "long",
                month: "long",
                day: "numeric",
                year: "numeric",
              })}
            >
              {add}
            </Title>
            <div className="metrics">
              <button className="metric hero" onClick={() => nav("Clients")}>
                <Users />
                Total clients<strong>{projects.length}</strong>
                <div className="art">
                  <u />
                  <u />
                  <u />
                  <u />
                  <u />
                </div>
              </button>
              {(
                [
                  ["In progress", active.length, Workflow, "Active"],
                  ["Awaiting approval", reviews.length, Clock3, "Review"],
                  [
                    leasing ? "Ready for move-in" : "Ready for kickoff",
                    ready.length,
                    CircleCheck,
                    "Ready",
                  ],
                ] as const
              ).map(([label, n, Icon, phase]) => (
                <button
                  className={"metric m" + phase}
                  key={label}
                  onClick={() => {
                    nav("Clients");
                    choose(phase);
                  }}
                >
                  <Icon />
                  {label}
                  <strong>{n}</strong>
                  <ArrowUpRight />
                </button>
              ))}
            </div>
            <div className="split">
              <Card
                name="Recent clients"
                action={
                  <button className="text" onClick={() => nav("Clients")}>
                    View all
                    <ArrowRight />
                  </button>
                }
                cls="table"
              >
                <div className="row labels">
                  <span>Client</span>
                  <span>Stage</span>
                  <span>Progress</span>
                  <span>Owner</span>
                </div>
                {list(projects.slice(0, 6))}
              </Card>
              <div className="stack">
                <Card
                  name="Needs attention"
                  action={<em>{attention.length}</em>}
                >
                  {attention.length ? (
                    attention.slice(0, 5).map(([id, task], i) => (
                      <button
                        className="row line attention"
                        key={i}
                        onClick={() => nav(id)}
                      >
                        <Tile p={client(id)} />
                        <span>
                          <b>{client(id).name}</b>
                          <small>{task}</small>
                        </span>
                        <ArrowUpRight />
                      </button>
                    ))
                  ) : (
                    <Empty>You’re caught up.</Empty>
                  )}
                </Card>
                <Card name="Latest activity">
                  {d.events.slice(0, 3).map((e) => (
                    <button
                      className="row line attention"
                      key={e.id}
                      onClick={() => nav(e.project)}
                    >
                      <span>
                        <b>{e.label}</b>
                        <small>
                          {client(e.project).name} · {date(e.at)}
                        </small>
                      </span>
                    </button>
                  ))}
                </Card>
              </div>
            </div>
          </>
        )}
        {["Clients", "Approvals"].includes(page) && (
          <>
            <Title
              title={page}
              sub={
                page === "Clients"
                  ? leasing
                    ? "Mark a lead as Won in LeadFlow to start a move-in."
                    : "Track each onboarding from intake to kickoff."
                  : "Review the brief and welcome email before setup."
              }
            >
              {add}
            </Title>
            <Card
              name={page === "Clients" ? "All clients" : "Waiting for review"}
              cls="table"
              action={
                <div className="line wrap">
                  <label className="search">
                    <Search />
                    <input
                      placeholder="Search clients"
                      aria-label="Search clients"
                      value={query}
                      onChange={(e) => search(e.target.value)}
                    />
                  </label>
                  {page === "Clients" && (
                    <select
                      aria-label="Stage"
                      value={filter}
                      onChange={(e) => choose(e.target.value)}
                    >
                      {[
                        "All",
                        "Intake",
                        "Planning",
                        "Review",
                        "Setup",
                        "Active",
                        "Ready",
                      ].map((v) => (
                        <option key={v}>{v}</option>
                      ))}
                    </select>
                  )}
                </div>
              }
            >
              <div className="row labels">
                <span>Client</span>
                <span>Stage</span>
                <span>Progress</span>
                <span>Owner</span>
              </div>
              {list(
                (page === "Clients" ? projects : reviews).filter(
                  (p) =>
                    p.name.toLowerCase().includes(query.toLowerCase()) &&
                    (filter === "All" || p.phase === filter),
                ),
              )}
            </Card>
          </>
        )}
        {page === "Workflow runs" && (
          <>
            <Title
              title={page}
              sub="Open a run to inspect its receipt or retry a failed step."
            />
            <Card name="Execution history" cls="pad">
              {runs([...failed, ...jobs.filter((j) => j.state !== "failed")])}
            </Card>
          </>
        )}
        {page === "Templates" && (
          <>
            <Title
              title={page}
              sub="Reuse an onboarding plan for each service."
            >
              {!leasing && (
                <button
                  className="primary"
                  onClick={() => open("New template")}
                >
                  <Plus />
                  New template
                </button>
              )}
            </Title>
            <div className="duo">
              {templates.map(({ id, spec }) => (
                <Card
                  name={spec.title}
                  key={id}
                  cls="pad"
                  action={<PanelsTopLeft />}
                >
                  {spec.tasks.map((t) => (
                    <p className="line" key={t}>
                      <CircleCheck />
                      {t}
                    </p>
                  ))}
                  <h4>{leasing ? "Confirmations" : "Access requests"}</h4>
                  {spec.access.join(" · ")}
                </Card>
              ))}
            </div>
          </>
        )}
        {page === "Integrations" && <Services d={d} />}
        {page.startsWith("lf-lead-") && !current && (
          <Empty>
            Move-in unavailable.{" "}
            <button onClick={() => nav("Clients")}>View clients</button>
          </Empty>
        )}
        {current && (
          <Detail
            key={current.id}
            p={current}
            d={d}
            act={act}
            busy={busy}
            nav={nav}
            runs={runs}
            retry={retry}
          />
        )}
      </main>
      {modal && (
        <Modal name={modal} close={() => open("")}>
          <NewForm
            d={d}
            template={modal === "New template"}
            busy={busy}
            msg={msg}
            submit={(payload) =>
              send(
                modal === "New client"
                  ? "projects"
                  : "template?agency=" + enc(agency),
                payload,
                (r) => {
                  open("");
                  if (r.id) nav(r.id);
                },
              )
            }
          />
        </Modal>
      )}
      {notice}
    </>
  );
}

function NewForm({
  d,
  template,
  busy,
  submit,
  msg,
}: {
  d: Board;
  template: boolean;
  busy: boolean;
  submit: (v: unknown) => void;
  msg: string;
}) {
  const nonce = useRef(crypto.randomUUID());
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        const f = Object.fromEntries(new FormData(e.currentTarget)) as Record<
          string,
          string
        >;
        const lines = (s: string) =>
          s
            .split("\n")
            .map((x) => x.trim())
            .filter(Boolean);
        submit(
          template
            ? { title: f.title, access: lines(f.access), tasks: lines(f.tasks) }
            : { ...f, nonce: nonce.current, agency: d.agency },
        );
      }}
    >
      {template ? (
        <>
          <label>
            Template name
            <input name="title" required maxLength={70} />
          </label>
          <label>
            Access requests · up to 6
            <textarea name="access" required placeholder="One per line" />
          </label>
          <label>
            Tasks · up to 8
            <textarea name="tasks" required placeholder="One per line" />
          </label>
        </>
      ) : (
        <>
          <label>
            Client name
            <input
              name="name"
              required
              maxLength={70}
              placeholder="Acme Studio"
            />
          </label>
          <label>
            Contact person
            <input name="contact" required maxLength={70} />
          </label>
          <label>
            Demo email
            <input
              type="email"
              name="email"
              pattern="[a-zA-Z0-9_.+\-]+@example\.com"
              required
              placeholder="alex@example.com"
            />
            <small>Use @example.com. Mail stays in the local inbox.</small>
          </label>
          <label>
            Template
            <select name="template">
              {d.templates.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.spec.title}
                </option>
              ))}
            </select>
          </label>
          <div className="duo">
            <label>
              Owner
              <select name="owner">
                {d.owners.map((o) => (
                  <option key={o}>{o}</option>
                ))}
              </select>
            </label>
            <label>
              Start date
              <input
                name="start"
                type="date"
                min="2020-01-01"
                max="2100-12-31"
                defaultValue={today()}
                required
              />
            </label>
          </div>
        </>
      )}
      {msg.startsWith("Error") && <p role="alert">{msg}</p>}
      <button className="primary" disabled={busy}>
        {template ? "Save template" : "Create client"}
        <ArrowRight />
      </button>
    </form>
  );
}
const localInfo: Record<string, string> = {
  n8n: "Plan, reminder and kickoff workflows",
  Qwen: "Private project brief generation",
  Mailpit: "SMTP capture for clients and team",
  Radicale: "CalDAV task dates and completion",
  PostgreSQL: "Clients, event history and jobs",
};
function Services({ d }: { d: Board }) {
  const { data, notice } = useData<Record<string, boolean>>("services");
  return (
    <>
      <Title
        title="Integrations"
        sub="Inspect the services behind each onboarding."
      >
        <a href={d.inbox} target="_blank" rel="noreferrer">
          Open inbox <ArrowUpRight />
        </a>
      </Title>
      <div className="duo">
        <Card name="Local services" cls="pad">
          {Object.entries(localInfo).map(([k, v]) => (
            <div className="item" key={k}>
              <div>
                <b>{k}</b>
                <small>{v}</small>
              </div>
              <Badge
                value={data?.[k] ? "Online" : data ? "Offline" : "Checking"}
              />
            </div>
          ))}
        </Card>
        <Card name="Cloud sandboxes" cls="pad">
          <p>
            Off by default. Provisioning requires server credentials and a
            separate confirmation on the client page.
          </p>
          {Object.entries(d.cloud).map(([k, v], i) => (
            <div className="item" key={k}>
              <div>
                <b>{k === "Drive" ? "Google Drive" : k}</b>
                <small>
                  {
                    [
                      "Project folders",
                      "Project list and tasks",
                      "Private channel",
                    ][i]
                  }
                </small>
              </div>
              <Badge value={v ? "Configured" : "Disabled"} />
            </div>
          ))}
        </Card>
      </div>
      {notice}
    </>
  );
}
type Action = (p: Client, a: string, extra?: object) => void;
function Detail({
  p,
  d,
  act,
  busy,
  nav,
  runs,
  retry,
}: {
  retry: (j: Job) => void;
  p: Client;
  d: Board;
  act: Action;
  busy: boolean;
  nav: (v: string) => void;
  runs: (rows: Job[]) => ReactNode;
}) {
  const url =
    location.protocol + "//" + location.hostname + ":8261/#" + p.token;
  const jobs = d.jobs.filter((j) => j.project === p.id);
  const failed = jobs.filter((j) => j.state === "failed");
  const running = jobs.some((j) => ["queued", "running"].includes(j.state));
  const active = p.phase === "Active",
    ready = p.phase === "Ready";
  const move = p.template === "movein";
  const invited = jobs.some((j) => j.kind === "invite" && j.state === "done");
  const access = Object.entries(p.access);
  return (
    <>
      <button className="text back" onClick={() => nav("Clients")}>
        <ArrowLeft />
        All clients
      </button>
      <Title
        title={p.name}
        sub={[p.plan.title, p.owner, "Starts " + date(p.start)].join("  ·  ")}
      >
        <Badge value={p.phase} />
        <a className="primary" href={url} target="_blank" rel="noreferrer">
          {move ? "Tenant portal" : "Client portal"}
          <ExternalLink />
        </a>
      </Title>
      {move && (
        <div className="line wrap source">
          <a
            className="text"
            href={"http://127.0.0.1:8193/leadflow#" + p.reference}
            target="_blank"
            rel="noreferrer"
          >
            LeadFlow · {p.reference} <ExternalLink />
          </a>
          <span>
            {invited
              ? "Invitation captured in Mailpit"
              : failed.some((j) => j.kind === "invite")
                ? "Invitation failed"
                : "Invitation pending"}
          </span>
        </div>
      )}
      {failed.map((j) => (
        <div className="alert line wrap" key={j.id}>
          <TriangleAlert />
          {j.kind} · {j.error} · {j.attempt} attempts
          <button
            disabled={
              busy || (Object.hasOwn(d.cloud, j.kind) && !d.targets?.[j.kind])
            }
            onClick={() => retry(j)}
          >
            Retry job
          </button>
        </div>
      ))}
      {running && (
        <div className="alert line">
          <Workflow />
          Processing{" "}
          {jobs.find((j) => ["queued", "running"].includes(j.state))?.kind}…
        </div>
      )}
      <div className="split detail">
        <div className="stack">
          {p.phase === "Intake" && (
            <Card name="Waiting for intake" cls="pad">
              <p>
                {move ? (
                  "Waiting for " +
                  p.contact +
                  " to share move-in plans. Open the tenant portal to try the sample intake."
                ) : (
                  <>
                    Open the client portal for {p.contact} to enter their goals,
                    upload files and confirm access.
                  </>
                )}
              </p>
            </Card>
          )}
          {p.phase === "Review" && (
            <Card
              key={p.revision ?? 0}
              name="Approve onboarding"
              cls="pad"
              action={
                <span className="line hint">
                  <Sparkles />
                  {p.brief?.model}
                </span>
              }
            >
              <p>
                {p.goal}
                {"\n"}
                {move ? "Household" : "Audience"} · {p.audience}
              </p>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  act(
                    p,
                    "approve",
                    Object.fromEntries(new FormData(e.currentTarget)),
                  );
                }}
              >
                <label>
                  {move ? "Move-in brief" : "Project brief"}
                  <textarea
                    required
                    name="brief"
                    maxLength={1600}
                    defaultValue={p.brief?.text}
                  />
                </label>
                <label>
                  Welcome email · {p.email}
                  <textarea
                    className="tall"
                    required
                    name="welcome"
                    maxLength={2000}
                    defaultValue={p.welcome}
                  />
                </label>
                <small>
                  Approval creates local folders, syncs calendar tasks and
                  captures two emails in Mailpit.
                </small>
                <div className="line wrap">
                  <button className="primary" disabled={busy}>
                    <Check />
                    Approve & set up
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => {
                      if (confirm("Reopen intake? Unsaved edits will be lost."))
                        act(p, "return");
                    }}
                  >
                    Reopen intake
                  </button>
                </div>
              </form>
            </Card>
          )}
          {(active || ready) && (
            <Card
              name={
                move
                  ? ready
                    ? "Ready for move-in"
                    : "Move-in checklist"
                  : ready
                    ? "Ready for kickoff"
                    : "Kickoff checklist"
              }
              cls="pad"
              action={
                <span className="line hint">
                  <CalendarDays />
                  CalDAV
                </span>
              }
            >
              {p.tasks.map((t, i) => (
                <button
                  key={i}
                  className={"item task " + (t.done ? "checked" : "")}
                  disabled={t.done || busy || ready}
                  onClick={() => act(p, "task", { item: String(i) })}
                >
                  {t.done ? <CircleCheck /> : <Circle />}
                  {t.title}
                  <small>{date(p.start, t.days)}</small>
                </button>
              ))}
              {ready ? (
                <p>Handoff captured in the team inbox.</p>
              ) : p.complete ? (
                <button
                  className="primary"
                  disabled={
                    busy ||
                    jobs.some(
                      (j) =>
                        ["progress", "handoff"].includes(j.kind) &&
                        j.state !== "done",
                    )
                  }
                  onClick={() => act(p, "finish")}
                >
                  Complete handoff
                  <ArrowRight />
                </button>
              ) : (
                <p>
                  {move
                    ? "Complete all tasks, receive move-in notes and verify both confirmations."
                    : "Finish tasks, receive a file and verify all access to unlock handoff."}
                </p>
              )}
            </Card>
          )}
          <Card
            name={move ? "Tenant confirmations" : "Access requests"}
            cls="pad"
          >
            {access.map(([k, v]) => (
              <div className="item" key={k}>
                <b>{k}</b>
                {v === "In review" ? (
                  <button
                    disabled={busy}
                    onClick={() => act(p, "verify", { item: k })}
                  >
                    Verify {k}
                  </button>
                ) : (
                  <Badge value={v} />
                )}
              </div>
            ))}
            <small>
              {move
                ? "Check each arrangement with the tenant before verifying."
                : "Check each permission in the provider before verifying. This checklist does not grant access."}
            </small>
            {active && !!p.pending.length && (
              <div className="item">
                <small>Next reminder · {stamp(p.due)}</small>
                <button
                  disabled={
                    busy ||
                    running ||
                    jobs.some(
                      (j) => j.kind === "reminder" && j.state === "failed",
                    )
                  }
                  onClick={() => act(p, "remind")}
                >
                  <Mail />
                  Send reminder
                </button>
              </div>
            )}
          </Card>
          <Card name={move ? "Tenant files" : "Client files"} cls="pad">
            {p.files.length ? (
              p.files.map((f) => (
                <a
                  key={f.id}
                  className="item"
                  href={"/api/files/" + p.id + "/" + f.id}
                >
                  <FileText />
                  {f.name}
                  <ArrowDownToLine />
                </a>
              ))
            ) : (
              <p>
                {move
                  ? "Waiting for move-in notes."
                  : "Waiting for brand assets."}
              </p>
            )}
          </Card>
          {p.brief && ["Setup", "Active", "Ready"].includes(p.phase) && (
            <Card name="Approved brief" cls="pad">
              <p>{p.brief.text}</p>
            </Card>
          )}
          <Card name="Workflow runs" cls="pad">
            {runs(jobs)}
            {active && (
              <button
                disabled={busy || running || !!failed.length}
                onClick={() => act(p, "test")}
              >
                <RotateCcw />
                Simulate calendar outage
              </button>
            )}
          </Card>
        </div>
        <div className="stack">
          <Card name="Contact" cls="pad">
            <b>{p.contact}</b>
            <small>{p.email}</small>
            {p.website && <p>{p.website}</p>}
            {p.goal && (
              <>
                <h4>{move ? "Move-in plans" : "Goal"}</h4>
                <p>{p.goal}</p>
                <h4>{move ? "Household" : "Audience"}</h4>
                <p>{p.audience}</p>
              </>
            )}
          </Card>
          <Card name="Activity" cls="pad">
            {d.events
              .filter((e) => e.project === p.id)
              .slice(0, 12)
              .map((e) => (
                <div className="event" key={e.id}>
                  {e.label}
                  <small>{stamp(e.at)}</small>
                </div>
              ))}
          </Card>
          {(active || ready) && (
            <Card name="Sandbox setup" cls="pad">
              {Object.entries(d.cloud).map(([k, v]) => (
                <div className="item" key={k}>
                  {k}
                  {!v ? (
                    <small>Disabled</small>
                  ) : jobs.some((j) => j.kind === k) ? (
                    <Badge value={jobs.find((j) => j.kind === k)!.state} />
                  ) : (
                    <button
                      disabled={busy}
                      onClick={() => {
                        if (
                          confirm(
                            "Create real test resources in the configured " +
                              k +
                              " sandbox " +
                              d.targets[k] +
                              "?",
                          )
                        )
                          act(p, "cloud", { item: k, target: d.targets[k] });
                      }}
                    >
                      Provision
                    </button>
                  )}
                </div>
              ))}
            </Card>
          )}
        </div>
      </div>
    </>
  );
}
function Portal() {
  const path = "portal/" + enc(token || "missing");
  const { data: p, send, busy, notice } = useData<Client>(path);
  const form = useRef<HTMLFormElement>(null);
  if (!p)
    return (
      <div className="center">
        <Logo />
        {token ? "Opening portal…" : "Open the link from your agency."}
        {token && notice}
      </div>
    );
  const ready = p.phase === "Ready";
  const move = p.template === "movein";
  function sample() {
    const f = form.current!;
    if (move) {
      f.goal.value =
        "A Saturday walkthrough and key pickup before the movers arrive at noon.";
      f.audience.value = "Two adults and a small dog";
      return;
    }
    f.goal.value =
      "Launch an online store for our new collection of ceramic tableware.";
    f.audience.value = "Home cooks and independent restaurants";
    f.website.value = "https://clay.example.com";
  }
  return (
    <div className="portal">
      <header>
        <Logo />
        <b>{p.agency}</b>
      </header>
      <section className="hero welcome">
        <small>
          {move ? "TENANT" : "CLIENT"} PORTAL · {p.name}
        </small>
        <h1>
          {ready
            ? move
              ? "Ready for move-in!"
              : "Ready for kickoff!"
            : "Welcome, " + p.contact.split(" ")[0] + "."}
        </h1>
        <p>
          {ready
            ? move
              ? "Your leasing agent will be in touch."
              : "Your project is ready. Your team will be in touch."
            : move
              ? "Share your move-in plans with " +
                p.owner +
                ". Use sample details only."
              : "Share your goals and assets with " + p.owner + "."}
        </p>
        <div className="art">
          <u />
          <u />
          <u />
          <u />
          <u />
        </div>
      </section>
      <div className="stack">
        {p.phase === "Intake" ? (
          <Card
            name={move ? "01   Move-in plans" : "01   Project details"}
            cls="pad"
            action={
              <button className="text" onClick={sample}>
                Fill sample
              </button>
            }
          >
            <form
              key={p.revision ?? 0}
              ref={form}
              onSubmit={(e) => {
                e.preventDefault();
                send(path, {
                  revision: p.revision ?? 0,
                  ...Object.fromEntries(new FormData(e.currentTarget)),
                });
              }}
            >
              <label>
                {move
                  ? "When would you like to move in and collect your keys?"
                  : "What would you like to achieve?"}
                <textarea
                  name="goal"
                  required
                  minLength={8}
                  maxLength={600}
                  defaultValue={p.goal || ""}
                />
              </label>
              <label>
                {move ? "Who is moving in?" : "Who is this for?"}
                <input
                  name="audience"
                  required
                  minLength={3}
                  maxLength={200}
                  defaultValue={p.audience || ""}
                />
              </label>
              {!move && (
                <label>
                  Website (optional)
                  <input
                    name="website"
                    type="url"
                    maxLength={120}
                    defaultValue={p.website || ""}
                  />
                </label>
              )}
              <button className="primary" disabled={busy}>
                {move ? "Submit plans" : "Submit brief"}
                <ArrowRight />
              </button>
            </form>
          </Card>
        ) : (
          <Card
            name={move ? "01   Plans received" : "01   Brief received"}
            action={<CircleCheck />}
            cls="pad"
          >
            <p>{p.goal}</p>
          </Card>
        )}
        <Card
          name={move ? "02   Move-in notes" : "02   Brand assets"}
          cls="pad"
        >
          <p>Demo files only · PDF, PNG, JPG or TXT · 5 MB each</p>
          {p.files.map((f) => (
            <div className="line item" key={f.id}>
              <FileText />
              {f.name}
              <Check />
            </div>
          ))}
          {!ready && p.files.length < 8 && (
            <label className="upload">
              <Upload />
              Upload file
              <input
                type="file"
                aria-label="Upload file"
                accept=".pdf,.jpg,.jpeg,.png,.txt"
                disabled={busy}
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) {
                    const data = new FormData();
                    data.set("file", file);
                    send(path + "/files", data);
                    e.target.value = "";
                  }
                }}
              />
            </label>
          )}
        </Card>
        <Card
          name={move ? "03   Confirm arrangements" : "03   Account access"}
          cls="pad"
        >
          <p>
            {move
              ? "Confirm each item after discussing it with your agent."
              : "After granting access through each provider, mark it shared for the agency to verify. Never submit passwords."}
          </p>
          {Object.entries(p.access).map(([key, value]) => (
            <div className="item" key={key}>
              <b>{key}</b>
              {value === "Requested" ? (
                <button
                  disabled={busy}
                  aria-label={
                    move ? "Confirm " + key : "Mark " + key + " shared"
                  }
                  onClick={() => send(path + "/access?item=" + enc(key), {})}
                >
                  {move ? "Confirm" : "Mark shared"}
                </button>
              ) : (
                <Badge value={value} />
              )}
            </div>
          ))}
        </Card>
      </div>
      {notice}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(
  portal ? <Portal /> : <App />,
);
