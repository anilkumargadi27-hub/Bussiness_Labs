import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  BookOpen,
  Mail,
  Files,
  Inbox as Tray,
  BarChart3,
  Settings2,
  ArrowUp,
  ChevronRight,
  ArrowUpRight,
  MapPin,
  SlidersHorizontal,
  PanelsTopLeft,
  Layers,
  Menu,
  X,
  Plus,
  Search,
  History,
  Check,
  Download,
  FileText,
  Globe2,
  ChevronDown,
  Send,
  LifeBuoy,
  CheckCheck,
  Sparkles,
  RefreshCw,
  Link2,
  BookMarked,
  Building2,
  Image,
  Clock,
  ArrowRight,
} from "lucide-react";
import "./style.css";
import { Recorder } from "./Recorder";
type Source = {
  url: string;
  title: string;
  text: string;
  caption?: string;
  image?: string;
  category?: string;
  folder?: string;
};
type Stats = {
  articles: number;
  catalog_entries: number;
  chunks: number;
  images: number;
  categories: string[];
  folders: string[];
  ingestion: {
    status: string;
    total?: number;
    checked?: number;
    ocr?: number;
    image_attempts?: number;
    unreadable?: number;
    failed?: number;
    finished?: number;
  };
};
type Health = {
  live: boolean;
  claude: boolean;
  database: string;
  operator: boolean;
  version: string;
  daily: number;
};
type Chat = {
  question: string;
  answer: string;
  id: string;
  sources: Source[];
  needs_human: boolean;
  model: string;
  latency_ms: number;
};
type Esc = { id: string; question: string; answer?: string; version?: number };
type MailItem = {
  id: string;
  subject: string;
  body: string;
  name: string;
  sender?: string;
  thread?: string;
};
type Draft = {
  id: string;
  mail: MailItem;
  kind: string;
  sources: Source[];
  text: string;
  decision?: string;
  sent?: string;
  reason?: string;
  next: string;
  risk: string;
  priority: string;
  model: string;
};
type MailData = {
  enabled: boolean;
  samples: MailItem[];
  history: Draft[];
  counts: Record<string, number>;
};
type Sample = { label: string; project: string; transcript: string };
type Req = {
  id: string;
  change: string;
  extra: boolean;
  description: string;
  feasibility: string;
  follow_up?: string;
  hours: number;
  source: string;
  before: string;
  acceptance: string;
  dependency: string;
  tasks: {
    task: string;
    low: number;
    likely: number;
    high: number;
    hours: number;
  }[];
  sources: Source[];
};
type Scope = Sample & {
  id: string;
  version: number;
  approved: boolean;
  summary: string;
  total: number;
  delta: number;
  deadline: string;
  previous_deadline: string;
  terms: string;
  requirements: Req[];
  removed: Req[];
  questions: string[];
  constraints: string[];
  model: string;
};
type Eval = {
  baselines?: {
    group: string;
    model: string;
    correct: number;
    total: number;
    median_ms: number;
    p95_ms: number;
  }[];
  groups?: {
    name: string;
    passed: number;
    total: number;
    ms: number;
    metric: string;
    failures: string[];
  }[];
  date?: string;
};
const tabs = [
  "Knowledge Brain",
  "Inbox Agent",
  "Scope Builder",
  "Review Queue",
  "Evaluations",
  "Settings",
];
const icons = [BookOpen, Mail, Files, Tray, BarChart3, Settings2];
const token = (localStorage.atlas ||= Array.from(
  crypto.getRandomValues(new Uint8Array(32)),
  (x) => x.toString(16).padStart(2, "0"),
).join(""));
let admin = "";
let instance = "";
const recoverySlot = "atlas.snapshot.v1";
let recoveryMessage = "";
let backupBlocked = false;
type Snapshot = { enabled: boolean; capsule?: string; saved?: number };
async function recoverWorkspace() {
  const capsule = localStorage.getItem(recoverySlot);
  if (!capsule) return;
  try {
    const status = await api<{ restored: boolean }>("workspace/recover", {
      capsule,
    });
    if (status.restored)
      recoveryMessage =
        "Your workspace was recovered on this device. Automatic simulation is paused.";
  } catch {
    backupBlocked = true;
    recoveryMessage =
      "Saved data could not be restored. Your last backup is preserved. Reload to retry.";
  }
}
async function checkpoint() {
  if (backupBlocked) return;
  try {
    const backup = await api<Snapshot>("workspace/snapshot");
    if (backup.capsule) {
      localStorage.setItem(recoverySlot, backup.capsule);
      localStorage.setItem("atlas.saved", String(backup.saved));
    }
  } catch {
    recoveryMessage =
      "The server saved your changes, but browser backup failed. Export your work from Settings.";
  }
}
async function api<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch("/api/" + path, {
    method: body ? "POST" : "GET",
    headers: {
      "X-Workspace": token,
      ...(instance ? { "X-Instance": instance } : {}),
      "X-Admin": admin,
      "X-Live": admin ? "true" : "false",
      "Content-Type": "application/json",
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  instance ||= r.headers.get("X-Instance") || "";
  if (!r.ok) {
    const d = await r.json().catch(() => ({}));
    throw Error(
      typeof d.detail === "string"
        ? d.detail
        : d.detail?.[0]?.msg || "Request failed. Check the service and retry.",
    );
  }
  if (body && !path.startsWith("workspace/")) await checkpoint();
  return path.endsWith("/pdf") ? (r.blob() as Promise<T>) : r.json();
}
function save(file: string, data: Blob) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(data);
  a.download = file;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
function Evidence({ sources }: { sources: Source[] }) {
  return (
    <>
      {sources.map((s) => (
        <div key={s.title} className="citation">
          {s.url ? (
            <a href={s.url} target="_blank" rel="noreferrer">
              <Link2 />
              {s.title}
              <ArrowUpRight />
            </a>
          ) : (
            <b>{s.title}</b>
          )}
          {s.folder && (
            <small>
              {s.category} / {s.folder}
            </small>
          )}
          {s.image && (
            <details>
              <summary>
                <Image /> Screenshot evidence
              </summary>
              <p>{s.caption}</p>
              <a href={s.image} rel="noreferrer" target="_blank">
                <img
                  loading="lazy"
                  src={s.image}
                  alt="View original help center screenshot"
                />
              </a>
            </details>
          )}
        </div>
      ))}
    </>
  );
}
const examples = [
  "How do I change the default search radius?",
  "Where can I customize my logo and slogan?",
  "How do I filter members by membership plan?",
  "How do I add fields to checkout?",
];
const prompts = [MapPin, PanelsTopLeft, SlidersHorizontal, Layers];
const page = () =>
  Math.max(
    0,
    tabs.findIndex(
      (t) => t.toLowerCase().replaceAll(" ", "-") === location.hash.slice(1),
    ),
  );
function App() {
  const [tab, set] = useState(page),
    [open, menu] = useState(false),
    [health, H] = useState<Health>(),
    [stats, S] = useState<Stats>(),
    [review, R] = useState<Esc[]>([]),
    [err, E] = useState(recoveryMessage),
    [busy, B] = useState(""),
    [nonce, N] = useState(0);
  function go(i: number) {
    location.hash = tabs[i].toLowerCase().replaceAll(" ", "-");
    set(i);
    menu(false);
    E("");
    window.scrollTo(0, 0);
  }
  function update() {
    N((n) => n + 1);
  }
  async function run(label: string, fn: () => Promise<void>) {
    B(label);
    E("");
    try {
      await fn();
      if (recoveryMessage) E(recoveryMessage);
      update();
    } catch (e) {
      E((e as Error).message);
    } finally {
      B("");
    }
  }
  useEffect(() => {
    window.onhashchange = () => set(page());
    return () => {
      window.onhashchange = null;
    };
  }, []);
  useEffect(() => {
    api<Health>("health")
      .then(H)
      .catch(() => E("Services are starting. Refresh in a moment."));
    api<Stats>("knowledge/stats")
      .then(S)
      .catch(() => {});
    api<Esc[]>("knowledge/escalations")
      .then(R)
      .catch(() => {});
  }, [nonce]);
  const count = review.filter((r) => !r.answer).length;
  const props = { go, run, nonce, stats, review, health, err: E };
  const Page = [Brain, Inbox, Builder, Queue, Results, Settings][tab];
  return (
    <div className="shell">
      {open && <div className="shade" onClick={() => menu(false)} />}
      <aside className={open ? "visible" : ""}>
        <div className="brand">
          <span className="mark">
            <Layers />
          </span>
          <div>
            Atlas<small>AI Tech Consultant</small>
          </div>
          <button
            className="mobile"
            onClick={() => menu(false)}
            aria-label="Close menu"
          >
            <X />
          </button>
        </div>
        <nav>
          {tabs.map((t, i) => {
            const Icon = icons[i];
            return (
              <React.Fragment key={t}>
                {[0, 3].includes(i) && (
                  <label>{i === 0 ? "Workspace" : "Management"}</label>
                )}
                <button
                  className={tab === i ? "active" : ""}
                  onClick={() => go(i)}
                >
                  <Icon />
                  {t}
                  {i === 3 && !!count && <em>{count}</em>}
                </button>
              </React.Fragment>
            );
          })}
        </nav>
        <div className="bottom">
          <div className="profile">
            <span className="avatar">BL</span>
            <div>
              Business Labs<small>Demo workspace</small>
            </div>
          </div>
        </div>
      </aside>
      <main>
        <header>
          <button
            className="mobile"
            onClick={() => menu(true)}
            aria-label="Open menu"
          >
            <Menu />
          </button>
          <span className="crumb">
            Workspace <ChevronRight />
          </span>
          <strong>{tabs[tab]}</strong>
          <div className="grow" />
          <button className="status" onClick={() => go(5)}>
            <i />
            {health?.live ? "Claude live" : "Demo mode"}
          </button>
          <button
            className="avatar"
            onClick={() => go(5)}
            aria-label="Workspace settings"
          >
            GA
          </button>
        </header>
        {err && (
          <div className="error" role="alert">
            {err}
            <button
              aria-label="Dismiss"
              onClick={() => {
                recoveryMessage = "";
                E("");
              }}
            >
              <X />
            </button>
          </div>
        )}
        {busy && (
          <div className="loading" role="status">
            <RefreshCw className="animate-spin" />
            {busy}
          </div>
        )}
        <fieldset disabled={!!busy} className="page">
          <Page {...props} />
        </fieldset>
      </main>
    </div>
  );
}
type Props = {
  run: (label: string, fn: () => Promise<void>) => Promise<void>;
  go: (i: number) => void;
  stats?: Stats;
  review: Esc[];
  health?: Health;
  nonce: number;
  err: (s: string) => void;
};
function Brain({ run, go, stats, err }: Props) {
  const [q, Q] = useState(""),
    [chat, C] = useState<Chat[]>([]),
    [hist, J] = useState<Chat[]>([]),
    [drawer, D] = useState(""),
    [articles, A] = useState<Source[]>([]),
    [offset, move] = useState(0),
    [loading, setLoading] = useState(false),
    [search, F] = useState("");
  async function ask(text: string) {
    if (!text.trim()) return;
    await run("Searching the knowledge base", async () => {
      const r = await api<Chat>("knowledge/query", {
        question: text,
        context: chat[0]?.question.slice(0, 480) || "",
      });
      C([r, ...chat]);
      Q("");
      D("");
    });
  }
  function panel(p: string) {
    D(drawer === p ? "" : p);
    F("");
    if (p === "history")
      api<Chat[]>("knowledge/history")
        .then(J)
        .catch((e) => err(e.message));
    move(0);
  }
  useEffect(() => {
    if (drawer !== "articles") return;
    setLoading(true);
    let active = true;
    const timer = setTimeout(() => {
      const params = new URLSearchParams({
        q: search,
        include_catalog: "true",
        offset: String(offset),
        limit: "21",
      });
      api<Source[]>("knowledge/articles?" + params)
        .then((rows) => {
          if (active) A(rows);
        })
        .catch((e) => {
          if (active) err(e.message);
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    }, 220);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [drawer, search, offset]);
  return (
    <>
      <div className="row wrap">
        <h1>Knowledge Brain</h1>
        <div className="grow" />
        <button className="outline" onClick={() => panel("history")}>
          <History />
          History
        </button>
        <button
          className="primary"
          onClick={() => {
            C([]);
            Q("");
            D("");
          }}
        >
          <Plus />
          New chat
        </button>
      </div>
      <div className="layout">
        <section>
          {drawer ? (
            <div className="panel stack">
              <div className="row">
                <h2>
                  {drawer === "history"
                    ? "Recent questions"
                    : "Source articles"}
                </h2>
                <div className="grow" />
                <button onClick={() => D("")}>
                  <X />
                </button>
              </div>
              <input
                placeholder={
                  drawer === "articles"
                    ? "Search all article titles and folders"
                    : "Search this list"
                }
                maxLength={160}
                value={search}
                onChange={(e) => {
                  move(0);
                  F(e.target.value);
                }}
              />
              {drawer === "history" ? (
                hist.length ? (
                  hist
                    .filter((h) =>
                      h.question.toLowerCase().includes(search.toLowerCase()),
                    )
                    .map((h) => (
                      <button
                        key={h.id}
                        className="listitem"
                        onClick={() => {
                          C([h]);
                          D("");
                        }}
                      >
                        {h.question}
                        <ArrowRight />
                      </button>
                    ))
                ) : (
                  <p>Your questions will appear here.</p>
                )
              ) : loading ? (
                <small>Searching the catalog…</small>
              ) : (
                <>
                  <div className="row wrap">
                    <small>Source catalog · Page {1 + offset / 20}</small>
                    <div className="grow" />
                    <button
                      className="outline"
                      disabled={!offset}
                      onClick={() => move(offset - 20)}
                    >
                      Previous
                    </button>
                    <button
                      className="outline"
                      disabled={articles.length < 21}
                      onClick={() => move(offset + 20)}
                    >
                      Next
                    </button>
                  </div>
                  {!articles.length && (
                    <small>No articles found. Try a different term.</small>
                  )}
                  {articles.slice(0, 20).map((a) => (
                    <a
                      key={a.url}
                      href={a.url}
                      rel="noreferrer"
                      target="_blank"
                      className="listitem"
                    >
                      <span>
                        {a.title}
                        <small>
                          {a.category} · {a.folder}
                        </small>
                      </span>
                      <ArrowUpRight />
                    </a>
                  ))}
                </>
              )}
            </div>
          ) : (
            <div className="panel conversation">
              {chat.length === 0 ? (
                <>
                  <div className="intro">
                    <div className="orbit">
                      <Sparkles />
                    </div>
                    <h2>What can I help you find?</h2>
                    <p>
                      Ask a question about Brilliant Directories and see the
                      sources behind the answer.
                    </p>
                  </div>
                  <div className="suggest">
                    {examples.map((e, i) => {
                      const Icon = prompts[i];
                      return (
                        <button key={e} onClick={() => ask(e)}>
                          <Icon />
                          {e}
                          <ArrowUpRight />
                        </button>
                      );
                    })}
                  </div>
                </>
              ) : (
                <div className="stack">
                  {chat.map((r) => (
                    <article key={r.id}>
                      <div className="bubble">{r.question}</div>
                      <h3>
                        <Sparkles /> {r.model}
                      </h3>
                      <p className="answer">{r.answer}</p>
                      <Evidence sources={r.sources} />
                      {r.needs_human && (
                        <button className="outline" onClick={() => go(3)}>
                          View expert request <ArrowRight />
                        </button>
                      )}
                      <small>{r.latency_ms} ms</small>
                    </article>
                  ))}
                </div>
              )}
              <form
                className="ask"
                onSubmit={(e) => {
                  e.preventDefault();
                  ask(q);
                }}
              >
                <textarea
                  aria-label="Question"
                  placeholder="Ask about features, settings, or policies…"
                  maxLength={3000}
                  value={q}
                  onChange={(e) => Q(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      ask(q);
                    }
                  }}
                />
                <div className="row">
                  <small>
                    <BookOpen /> Brilliant Directories
                  </small>
                  <div className="grow" />
                  <button
                    className="primary"
                    disabled={q.trim().length < 2}
                    aria-label="Ask question"
                  >
                    <ArrowUp />
                  </button>
                </div>
              </form>
            </div>
          )}
        </section>
        <div className="stack">
          <div className="panel stats">
            <h3>
              <BookMarked /> Knowledge base
            </h3>
            <div className="site">
              <Globe2 /> Brilliant Directories
            </div>
            {[
              ["Indexed pages", stats?.articles],
              ["Catalog entries", stats?.catalog_entries],
              ["Text chunks", stats?.chunks],
              ["Screenshots", stats?.images],
              ["Categories", stats?.categories.length],
              ["Folders", stats?.folders.length],
            ].map(([name, n]) => (
              <div className="metric" key={name}>
                <span>{name}</span>
                <b>{n ?? "—"}</b>
              </div>
            ))}
            <button className="outline full" onClick={() => panel("articles")}>
              Browse sources <ArrowRight />
            </button>
          </div>
          <div className="hint">
            <LifeBuoy />
            <h3>Need an expert?</h3>
            <p>
              Unanswered questions go to your review queue. Teach Atlas a
              verified answer there.
            </p>
            <button onClick={() => go(3)}>
              Open review queue <ArrowRight />
            </button>
          </div>
        </div>
      </div>
    </>
  );
}
function Inbox({ run, err, nonce, go }: Props) {
  const [data, L] = useState<MailData>(),
    [id, I] = useState("M01"),
    [filter, F] = useState(""),
    [tone, T] = useState("Professional"),
    [version, V] = useState("v2"),
    [draft, D] = useState<Draft>(),
    [text, W] = useState(""),
    [reason, R] = useState(""),
    [custom, M] = useState<MailItem>({
      id: "",
      name: "",
      subject: "",
      body: "",
    }),
    [notice, P] = useState("");
  useEffect(() => {
    api<MailData>("inbox/list")
      .then(L)
      .catch((e) => err(e.message));
  }, [nonce]);
  if (!data) return <p>Opening your inbox…</p>;
  const items = [
    ...data.samples,
    ...data.history
      .map((h) => h.mail)
      .filter(
        (m, i, a) =>
          m.id.startsWith("custom") && a.findIndex((x) => x.id === m.id) === i,
      ),
  ];
  const owned = items.filter(
    (m) => m.id.startsWith("import-") || m.id.startsWith("custom"),
  );
  const unique = new Set(owned.map((m) => m.body.trim().toLowerCase())).size;
  const mail = items.find((m) => m.id === id) || custom;
  const past = data.history.filter((h) => h.mail.id === mail.id);
  const done = past.some((h) =>
    ["Approve", "Automatic", "Replace"].includes(h.decision || ""),
  );
  function select(id: string) {
    I(id);
    D(undefined);
    W("");
    R("");
    P("");
  }
  function generate() {
    run("Checking sources and drafting a reply", async () => {
      const d = await api<Draft>("inbox/draft", { mail, tone, version });
      if (d.decision === "Automatic") {
        D(undefined);
        I(d.mail.id);
        P("Automatic simulated delivery · review the reply in history.");
        return;
      }
      D(d);
      W(d.text);
      P("");
      I(d.mail.id);
    });
  }
  function decide(decision: string) {
    run("Saving review", async () => {
      const r = await api<{ streak: number; eligible: boolean }>(
        "inbox/review",
        { id: draft?.id, decision, text, reason },
      );
      if (decision === "Escalate")
        await api("knowledge/escalations", {
          question: mail.body.slice(0, 3000),
        });
      P(
        (["Approve", "Replace"].includes(decision)
          ? "Simulated delivery recorded"
          : decision === "Reject"
            ? "Draft rejected"
            : "Added to review queue") +
          " · " +
          r.streak +
          "/20 unchanged" +
          (r.eligible ? " · Eligible for supervised automation" : ""),
      );
      D(undefined);
    });
  }
  return (
    <>
      <div className="row wrap">
        <h1>Inbox Agent</h1>
        <div className="grow" />
        {owned.length > 0 && (
          <button
            className="outline"
            onClick={() =>
              save(
                "workspace-emails.json",
                new Blob([JSON.stringify(owned, null, 2)], {
                  type: "application/json",
                }),
              )
            }
          >
            <Download /> Export emails
          </button>
        )}
        <label className="outline">
          Import JSON
          <input
            type="file"
            accept=".json"
            hidden
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file)
                run("Importing email examples", async () => {
                  const list = JSON.parse(await file.text());
                  const r = await api<{ count: number }>("inbox/import", list);
                  P(r.count + " examples imported");
                });
            }}
          />
        </label>
        <button
          className="primary"
          onClick={() => {
            select("");
            M({
              id: "custom" + crypto.randomUUID(),
              name: "",
              body: "",
              subject: "",
            });
          }}
        >
          <Plus />
          New email
        </button>
      </div>
      <div className="split">
        <div className="panel inbox">
          <h3>
            <Mail />
            Inbox · {items.length}
          </h3>
          <small>Workspace emails · {unique} distinct messages</small>
          <button
            className="outline full"
            onClick={() =>
              run("Updating demo automation", async () => {
                await api("inbox/toggle", { enabled: !data.enabled });
              })
            }
          >
            {data.enabled ? "Pause" : "Enable"} auto simulation at 20
          </button>
          <input
            placeholder="Search sender or subject"
            aria-label="Search mail"
            value={filter}
            onChange={(e) => F(e.target.value)}
          />
          <div className="mailList">
            {items
              .filter((i) =>
                (i.name + i.subject)
                  .toLowerCase()
                  .includes(filter.toLowerCase()),
              )
              .map((m) => (
                <button
                  className={id === m.id ? "selected" : ""}
                  key={m.id}
                  onClick={() => select(m.id)}
                >
                  <b>{m.name}</b>
                  <small>{m.subject}</small>
                </button>
              ))}
          </div>
        </div>
        <div className="stack">
          <div className="panel stack">
            {id ? (
              <>
                <small>
                  {mail.sender || mail.name} ·{" "}
                  {id.startsWith("M")
                    ? "Synthetic sample"
                    : "Workspace example"}
                </small>
                <h2>{mail.subject}</h2>
                <p>{mail.body}</p>
              </>
            ) : (
              <>
                <h2>New message</h2>
                <small>
                  Write a fictional email. Save it for later or generate a reply
                  immediately.
                </small>
                <input
                  value={custom.name}
                  placeholder="Sender name"
                  onChange={(e) => M({ ...custom, name: e.target.value })}
                />
                <input
                  value={custom.subject}
                  placeholder="Subject"
                  onChange={(e) => M({ ...custom, subject: e.target.value })}
                />
                <textarea
                  value={custom.body}
                  placeholder="Message · fictional data only"
                  onChange={(e) => M({ ...custom, body: e.target.value })}
                />
                <button
                  className="outline"
                  disabled={
                    !custom.name.trim() ||
                    !custom.subject.trim() ||
                    custom.body.trim().length < 3
                  }
                  onClick={() =>
                    run("Saving message", async () => {
                      const result = await api<{ ids: string[] }>(
                        "inbox/import",
                        [custom],
                      );
                      select(result.ids[0]);
                      P("Message saved to your workspace.");
                    })
                  }
                >
                  Save email
                </button>
              </>
            )}
            {!done && (
              <div className="row wrap">
                <select
                  aria-label="Tone"
                  value={tone}
                  onChange={(e) => T(e.target.value)}
                >
                  {["Professional", "Friendly", "Concise", "Empathetic"].map(
                    (t) => (
                      <option key={t}>{t}</option>
                    ),
                  )}
                </select>
                <select
                  aria-label="Prompt version"
                  value={version}
                  onChange={(e) => V(e.target.value)}
                >
                  <option value="v2">Feedback v2</option>
                  <option value="v1">Baseline v1</option>
                </select>
                <button className="primary" onClick={generate}>
                  <Sparkles />
                  {draft ? "Regenerate" : "Draft reply"}
                </button>
              </div>
            )}
          </div>
          {notice && (
            <div role="status" className="success">
              {notice}
            </div>
          )}
          {draft && (
            <div className="panel stack">
              <div className="row wrap">
                <h2>Reply draft</h2>
                <span className="badge">{draft.kind}</span>
                <span className="badge">
                  {draft.risk} risk · {draft.priority}
                </span>
              </div>
              <small>
                {draft.model} · {draft.next} · {data.counts[draft.kind] || 0}/20
                unchanged
              </small>
              <textarea
                aria-label="Reply"
                rows={9}
                value={text}
                onChange={(e) => W(e.target.value)}
              />
              <Evidence sources={draft.sources} />
              <input
                list="reasons"
                placeholder="Correction reason, e.g. Too long"
                value={reason}
                onChange={(e) => R(e.target.value)}
              />
              <datalist id="reasons">
                <option>Too long</option>
                <option>Missing evidence</option>
                <option>Wrong tone</option>
              </datalist>
              <div className="row wrap">
                {["Approve", "Replace", "Reject", "Escalate"].map((d) => (
                  <button
                    key={d}
                    className={d === "Approve" ? "primary" : "outline"}
                    onClick={() => decide(d)}
                    disabled={
                      !text.trim() || (d === "Replace" && draft.text === text)
                    }
                  >
                    {d === "Approve" ? "Approve & simulate send" : d}
                  </button>
                ))}
              </div>
              <small>
                Replace records your own edited reply. No real email leaves this
                demo.
              </small>
            </div>
          )}
          <div className="panel stack">
            <h3>
              <History />
              Review history
            </h3>
            {!past.length && <p>Generate a reply to begin a review.</p>}
            {past.map((h) => (
              <details key={h.id}>
                <summary>
                  {h.kind} · {h.decision || "Draft"} · {h.reason}
                </summary>
                <p>{h.text}</p>
                {h.sent && <p>Reviewed text — {h.sent}</p>}
              </details>
            ))}
            <button onClick={() => go(3)}>
              View approval streaks <ArrowRight />
            </button>
          </div>
        </div>
      </div>
    </>
  );
}
function Builder({ run, err, nonce }: Props) {
  const [samples, U] = useState<Sample[]>([]),
    [past, P] = useState<Scope[]>([]),
    [current, C] = useState<Scope>(),
    [project, J] = useState(""),
    [transcript, T] = useState("");
  function pick(m: Sample) {
    J(m.project);
    T(m.transcript);
    C(undefined);
  }
  useEffect(() => {
    api<Sample[]>("scope/samples")
      .then((m) => {
        U(m);
        pick(m[0]);
      })
      .catch((e) => err(e.message));
  }, []);
  useEffect(() => {
    api<Scope[]>("scope")
      .then(P)
      .catch((e) => err(e.message));
  }, [nonce]);
  const base = past
    .filter((p) => p.approved && p.project === project)
    .sort((a, b) => b.version - a.version)[0];
  const d = current;
  return (
    <>
      <div className="row wrap">
        <h1>Scope Builder</h1>
        <div className="grow" />
        <select
          aria-label="Version history"
          value={d?.id || ""}
          onChange={(e) => {
            const selected = past.find((p) => p.id === e.target.value);
            if (selected) {
              J(selected.project);
              T(selected.transcript);
            }
            C(selected);
          }}
        >
          <option value="">Version history</option>
          {past.map((p) => (
            <option key={p.id} value={p.id}>
              {p.project} · v{p.version} · {p.approved ? "Approved" : "Draft"}
            </option>
          ))}
        </select>
      </div>
      <div className="stack">
        <div className="panel stack">
          <div className="row wrap">
            <h2>Meeting transcript</h2>
            <div className="grow" />
            <label className="outline">
              <FileText />
              Upload transcript
              <input
                type="file"
                accept=".txt,.vtt,.srt"
                hidden
                onChange={async (e) => {
                  const f = e.target.files?.[0];
                  if (f) {
                    e.target.value = "";
                    if (f.size > 600000)
                      return err("Choose a transcript smaller than 600 KB.");
                    const raw = await f.text();
                    const clean = /\.(srt|vtt)$/i.test(f.name)
                      ? raw
                          .replace(/\r/g, "")
                          .split("\n")
                          .filter(
                            (line) =>
                              !/^\s*(WEBVTT|\d+$)/i.test(line) &&
                              !line.includes("-->"),
                          )
                          .map((line) =>
                            line
                              .replace(/<v\s+([^>]+)>/g, "$1: ")
                              .replace(/<[^>]+>/g, "")
                              .trim(),
                          )
                          .filter(Boolean)
                          .join("\n")
                      : raw;
                    if (clean.length > 120000)
                      return err(
                        "Split this transcript into parts of up to 120,000 characters.",
                      );
                    C(undefined);
                    T(clean);
                  }
                }}
              />
            </label>
          </div>
          <small>
            Upload TXT, SRT or VTT, paste a transcript or try a sample. Approve
            A before running the follow-up.
          </small>
          <div className="row wrap">
            {samples.map((m) => (
              <button
                key={m.label}
                className={
                  "outline " + (transcript === m.transcript ? "selected" : "")
                }
                onClick={() => pick(m)}
              >
                {m.label}
              </button>
            ))}
          </div>
          <Recorder />
          <input
            aria-label="Project"
            placeholder="Project name"
            value={project}
            onChange={(e) => {
              J(e.target.value);
              C(undefined);
            }}
          />
          <textarea
            aria-label="Transcript"
            rows={6}
            value={transcript}
            onChange={(e) => {
              T(e.target.value);
              C(undefined);
            }}
          />
          <div className="row wrap">
            <small>
              {base
                ? "Comparing against approved v" + base.version
                : "New baseline"}{" "}
              · {transcript.length} characters
            </small>
            <div className="grow" />
            <button
              className="primary"
              disabled={!project.trim() || transcript.length < 12}
              onClick={() =>
                run(
                  "Extracting requirements and checking feasibility",
                  async () => {
                    C(
                      await api<Scope>("scope", {
                        project,
                        transcript,
                        baseline: base?.id,
                      }),
                    );
                    setTimeout(
                      () =>
                        document
                          .querySelector("#proposal")
                          ?.scrollIntoView({ behavior: "smooth" }),
                      100,
                    );
                  },
                )
              }
            >
              <Sparkles />
              Build scope
            </button>
          </div>
        </div>
        {d && (
          <div id="proposal" className="panel stack">
            <div className="row wrap">
              <h2>
                {d.project} · v{d.version}
              </h2>
              <span className="badge">{d.approved ? "Approved" : "Draft"}</span>
              <small>{d.model}</small>
            </div>
            <p>{d.summary}</p>
            <div className="summary">
              <div>
                <small>Deliverables</small>
                <h2>{d.requirements.length}</h2>
              </div>
              <div>
                <small>Expected hours</small>
                <h2>{d.total} h</h2>
              </div>
              <div>
                <small>Effort change</small>
                <h2>
                  {d.delta > 0 ? "+" : ""}
                  {d.delta} h
                </h2>
              </div>
            </div>
            {d.previous_deadline && d.previous_deadline !== d.deadline && (
              <small>Previous target · {d.previous_deadline}</small>
            )}
            <p>
              <b>Target</b> · {d.deadline}
            </p>
            <h3>Scope & estimates</h3>
            {d.requirements.map((r) => (
              <details key={r.id}>
                <summary>
                  <span className="badge">{r.change}</span> {r.description} ·{" "}
                  {r.hours} h
                </summary>
                {r.before && <p>Previously · {r.before}</p>}
                {r.extra && <b>Review for additional quotation</b>}
                <p>
                  {r.feasibility} · {r.dependency}
                </p>
                <small>{r.source}</small>
                <Evidence sources={r.sources} />
                <p>{r.acceptance}</p>
                {r.follow_up && <p className="hint">{r.follow_up}</p>}
                <div className="table">
                  <table>
                    <thead>
                      <tr>
                        {["Task", "Low", "Likely", "High", "PERT"].map((k) => (
                          <th key={k}>{k}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {r.tasks.map((t) => (
                        <tr key={t.task}>
                          <td>{t.task}</td>
                          <td>{t.low}</td>
                          <td>{t.likely}</td>
                          <td>{t.high}</td>
                          <td>{t.hours}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </details>
            ))}
            {d.removed.map((r) => (
              <p key={r.id}>Removed · {r.description}</p>
            ))}
            <h3>Questions & constraints</h3>
            {[...d.questions, ...d.constraints].map((q, i) => (
              <p key={i}>{q}</p>
            ))}
            <h3>Proposal</h3>
            <p>{d.terms}</p>
            <div className="row wrap">
              {!d.approved && (
                <button
                  className="primary"
                  onClick={() =>
                    run("Saving approved version", async () =>
                      C(await api<Scope>("scope/" + d.id + "/approve", {})),
                    )
                  }
                >
                  <Check />
                  Approve scope
                </button>
              )}
              <button
                className="outline"
                onClick={() =>
                  run("Preparing proposal", async () =>
                    save(
                      "proposal.pdf",
                      await api<Blob>("scope/" + d.id + "/pdf"),
                    ),
                  )
                }
              >
                <Download />
                Proposal PDF
              </button>
              <button
                className="outline"
                onClick={() =>
                  save("scope.json", new Blob([JSON.stringify(d, null, 2)]))
                }
              >
                Export JSON
              </button>
            </div>
          </div>
        )}
      </div>
    </>
  );
}
function Queue({ review, run, nonce, err }: Props) {
  const [answers, A] = useState<Record<string, string>>({}),
    [counts, L] = useState<Record<string, number>>({});
  useEffect(() => {
    api<MailData>("inbox/list")
      .then((d) => L(d.counts))
      .catch((e) => err(e.message));
  }, [nonce]);
  return (
    <>
      <h1>Review Queue</h1>
      <div className="stack">
        <div className="panel stack">
          <h2>Expert requests</h2>
          <p>
            Reviewed answers stay in this browser’s demo workspace and apply to
            matching questions.
          </p>
          {!review.length && <small>There are no expert requests yet.</small>}
          {review.map((r) => (
            <div key={r.id} className="stack divider">
              <b>{r.question}</b>
              {r.answer && (
                <p>
                  Version {r.version} · {r.answer}
                </p>
              )}
              <textarea
                placeholder="Enter a verified answer"
                value={answers[r.id] ?? ""}
                onChange={(e) => A({ ...answers, [r.id]: e.target.value })}
              />
              <button
                className="primary"
                disabled={(answers[r.id] || "").trim().length < 3}
                onClick={() =>
                  run("Saving workspace answer", async () => {
                    await api("knowledge/escalations/" + r.id + "/resolve", {
                      answer: answers[r.id],
                    });
                    A({ ...answers, [r.id]: "" });
                  })
                }
              >
                Save expert answer
              </button>
            </div>
          ))}
        </div>
        <div className="panel stack">
          <h2>Approval streaks</h2>
          <p>
            Only unchanged, low-risk, grounded replies count. Edits and
            rejections reset the category. External sending stays off.
          </p>
          {Object.entries(counts).map(([k, n]) => (
            <div key={k}>
              <b>
                {k} · {n} / 20 {n >= 20 ? "Eligible" : ""}
              </b>
              <progress max={20} value={n} />
            </div>
          ))}
          {!Object.keys(counts).length && (
            <small>Review an inbox draft to start a streak.</small>
          )}
        </div>
      </div>
    </>
  );
}
function Results({ err }: Props) {
  const [data, L] = useState<Eval>();
  const [reviews, setReviews] = useState<Draft[]>([]);
  useEffect(() => {
    api<MailData>("inbox/list")
      .then((d) =>
        setReviews(
          d.history.filter((h) =>
            ["Approve", "Reject", "Replace", "Escalate"].includes(
              h.decision || "",
            ),
          ),
        ),
      )
      .catch((e) => err(e.message));
    api<Eval>("evaluations")
      .then(L)
      .catch((e) => err(e.message));
  }, []);
  return (
    <>
      <h1>Evaluations</h1>
      <div className="stack">
        <div className="panel stack">
          <h2>Regression results</h2>
          <p>
            Offline checks from the repository ·{" "}
            {data?.date || "No published run yet"}
          </p>
          {data?.groups?.map((g) => (
            <div className="stack divider" key={g.name}>
              <div className="row wrap">
                <h3>{g.name}</h3>
                <div className="grow" />
                <b>
                  {g.passed} / {g.total}
                </b>
              </div>
              <progress max={g.total} value={g.passed} />
              <small>
                {g.metric} · {g.ms} ms median
              </small>
              {g.failures.length > 0 && (
                <small>Review {g.failures.join(", ")}</small>
              )}
            </div>
          ))}
        </div>
        <div className="panel stack">
          <h2>Local model comparison</h2>
          <p>
            Two local classifiers predict the first source, email intent or
            first meeting topic. These tests measure classification only. No
            provider calls were made.
          </p>
          <div className="table">
            <table>
              <thead>
                <tr>
                  <th>Task</th>
                  <th>Classifier</th>
                  <th>Matches</th>
                  <th>Median ms</th>
                  <th>P95 ms</th>
                </tr>
              </thead>
              <tbody>
                {data?.baselines?.map((row) => (
                  <tr key={row.group + row.model}>
                    <td>{row.group}</td>
                    <td>{row.model}</td>
                    <td>
                      {row.correct} / {row.total}
                    </td>
                    <td>{row.median_ms}</td>
                    <td>{row.p95_ms}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <a
            href="https://github.com/anilkumargadi27-hub/Bussiness_Labs/blob/main/evaluations/results/local_models.json"
            target="_blank"
            rel="noreferrer"
          >
            Inspect individual predictions <ArrowUpRight />
          </a>
        </div>
        <div className="panel stack">
          <h2>Workspace feedback</h2>
          <small>
            Manual decisions from the latest 200 drafts. Automatic simulation is
            excluded.
          </small>
          {!reviews.length && (
            <p>Review an inbox reply to see how often drafts need editing.</p>
          )}
          {reviews.length > 0 && (
            <>
              <div className="summary">
                <div>
                  <small>Reviewed</small>
                  <h2>{reviews.length}</h2>
                </div>
                <div>
                  <small>Approved as written</small>
                  <h2>
                    {
                      reviews.filter(
                        (h) => h.decision === "Approve" && h.text === h.sent,
                      ).length
                    }
                  </h2>
                </div>
                <div>
                  <small>Edited or replaced</small>
                  <h2>
                    {
                      reviews.filter(
                        (h) =>
                          h.decision === "Replace" ||
                          (h.decision === "Approve" && h.text !== h.sent),
                      ).length
                    }
                  </h2>
                </div>
              </div>
              {Array.from(new Set(reviews.map((h) => h.kind))).map((kind) => {
                const same = reviews.filter((h) => h.kind === kind);
                const edits = same.filter(
                  (h) =>
                    ["Approve", "Replace"].includes(h.decision || "") &&
                    h.text !== h.sent &&
                    h.reason?.trim().toLowerCase() === "too long",
                );
                return (
                  <p key={kind}>
                    {kind} · {same.length} reviewed · {edits.length} length
                    corrections ·{" "}
                    {edits.length >= 2
                      ? "Shorter v2 replies enabled"
                      : "Default length"}
                  </p>
                );
              })}
              <button
                className="outline"
                onClick={() =>
                  save(
                    "review-history.json",
                    new Blob([JSON.stringify(reviews, null, 2)], {
                      type: "application/json",
                    }),
                  )
                }
              >
                <Download /> Export review history
              </button>
            </>
          )}
        </div>
        <div className="hint">
          <h3>Live Claude comparison</h3>
          <p>
            No verified live model measurements have been published. Cost and
            latency are pending.
          </p>
          <a
            href="https://github.com/anilkumargadi27-hub/Bussiness_Labs/blob/main/EVALS.md"
            target="_blank"
            rel="noreferrer"
          >
            Evaluation report <ArrowUpRight />
          </a>
        </div>
      </div>
    </>
  );
}
function Settings({ health, stats, run, nonce }: Props) {
  const [secret, K] = useState(""),
    [events, A] = useState<{ id: string; action: string; label: string }[]>([]);
  useEffect(() => {
    api<typeof events>("activity")
      .then(A)
      .catch(() => {});
  }, [nonce]);
  return (
    <>
      <h1>Settings</h1>
      <div className="stack">
        <div className="panel stack">
          <h2>Business Labs</h2>
          <p>
            This is an isolated demo. Use fictional data. Local files on the
            public host can reset on restart or redeploy. Export important
            scopes before leaving.
          </p>
          <small>
            {health?.database} · {health?.version.slice(0, 10)} ·{" "}
            {health?.claude ? "Claude configured" : "Local retrieval and rules"}
          </small>
          <a href="/docs" target="_blank">
            API documentation <ArrowUpRight />
          </a>
        </div>
        <div className="panel stack">
          <Recorder camera />
        </div>
        <div className="panel stack">
          <h3>Workspace recovery</h3>
          <p>
            {localStorage.getItem(recoverySlot)
              ? "Last encrypted browser copy · " +
                new Date(
                  Number(localStorage.getItem("atlas.saved")) * 1000,
                ).toLocaleString()
              : "No browser backup saved yet."}
          </p>
          <small>
            On this demo, return in the same browser after a restart to restore
            saved work into an empty workspace. Clearing site data removes your
            copy. Download a readable archive before switching devices.
          </small>
          <button
            className="outline"
            onClick={() =>
              run("Preparing your archive", async () => {
                const [scopes, inbox, expert, chat] = await Promise.all([
                  api<Scope[]>("scope"),
                  api<MailData>("inbox/list"),
                  api<Esc[]>("knowledge/escalations"),
                  api<Chat[]>("knowledge/history"),
                ]);
                save(
                  "atlas-workspace.json",
                  new Blob(
                    [
                      JSON.stringify(
                        {
                          exported: new Date().toISOString(),
                          scopes,
                          emails: inbox.samples.filter((m) =>
                            m.id.startsWith("import-"),
                          ),
                          reviews: inbox.history,
                          counts: inbox.counts,
                          expert,
                          chat,
                        },
                        null,
                        2,
                      ),
                    ],
                    { type: "application/json" },
                  ),
                );
              })
            }
          >
            <Download /> Export recent work
          </button>
        </div>
        <div className="panel stack">
          <h3>Knowledge sync</h3>
          <p>
            {stats?.ingestion.status} · {stats?.ingestion.checked ?? 0} pages
            checked · {stats?.ingestion.failed ?? 0} failed
            {stats?.ingestion.image_attempts !== undefined && (
              <small>
                Image text extracted from {stats.ingestion.ocr} of{" "}
                {stats.ingestion.image_attempts} attempts ·{" "}
                {stats.ingestion.unreadable} unreadable
              </small>
            )}
          </p>
          <small>
            {health?.daily
              ? "Daily batch limit " + health.daily
              : "Manual sync"}{" "}
            · Source articles are maintained by an operator.
          </small>
          {health?.operator && (
            <button
              className="outline"
              onClick={() =>
                run("Starting crawl", async () => {
                  await api("knowledge/ingestion/run?limit=25", {});
                })
              }
            >
              Sync batch
            </button>
          )}
          <button
            className="outline"
            onClick={() => run("Checking status", async () => {})}
          >
            Refresh status
          </button>
        </div>
        {health?.claude && (
          <div className="panel stack">
            <h3>Operator access</h3>
            <input
              type="password"
              value={secret}
              placeholder="Operator token"
              onChange={(e) => K(e.target.value)}
            />
            <button
              className="outline"
              onClick={() =>
                run("Updating session", async () => {
                  admin = secret;
                  K("");
                  if (!(await api<Health>("health")).operator && admin) {
                    admin = "";
                    throw Error("Invalid operator token");
                  }
                })
              }
            >
              Update session
            </button>
          </div>
        )}
        <div className="panel stack">
          <h3>Workspace activity</h3>
          {events.slice(0, 20).map((e) => (
            <small key={e.id}>
              {e.action} · {e.label}
            </small>
          ))}
        </div>
      </div>
    </>
  );
}
const root = createRoot(document.getElementById("root")!);
if (localStorage.getItem(recoverySlot))
  root.render(
    <main className="page">
      <p>Opening your saved workspace…</p>
    </main>,
  );
recoverWorkspace().finally(() => root.render(<App />));
