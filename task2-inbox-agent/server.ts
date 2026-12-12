import { createServer } from "node:http";
import { DatabaseSync } from "node:sqlite";
import { randomUUID } from "node:crypto";
import { readFileSync, mkdirSync } from "node:fs";
import { draft, RequestData, Review, streak } from "./logic.ts";
import { ZodError } from "zod";
const root = process.env.DATA_DIR || "data";
mkdirSync(root, { recursive: true });
const db = new DatabaseSync(root + "/inbox.db");
db.exec(
  "CREATE TABLE IF NOT EXISTS drafts(space TEXT, id TEXT PRIMARY KEY, mail TEXT, body TEXT, decision TEXT, sent TEXT, reason TEXT, created INTEGER, reviewed INTEGER, kind TEXT); CREATE INDEX IF NOT EXISTS bymail ON drafts(space,mail); CREATE TABLE IF NOT EXISTS counts(space TEXT,kind TEXT,n INTEGER,PRIMARY KEY(space,kind));CREATE TABLE IF NOT EXISTS deliveries(space TEXT,mail TEXT,PRIMARY KEY(space,mail))",
);
const samples = JSON.parse(readFileSync("datasets/emails.json", "utf8")).map(
  ({ id, name, body, subject, thread, sender }: Record<string, string>) => ({
    id,
    name,
    body,
    subject,
    thread,
    sender,
  }),
);
type Draft = Awaited<ReturnType<typeof draft>>;
function history(s: string) {
  return db
    .prepare("SELECT * FROM drafts WHERE space=? ORDER BY rowid DESC LIMIT 200")
    .all(s)
    .map((r) => ({
      ...(JSON.parse(String(r.body)) as Draft),
      id: String(r.id),
      decision: r.decision,
      sent: r.sent,
      reason: r.reason,
      time: r.created,
    }));
}
createServer(async (req, res) => {
  function send(body: unknown, status = 200) {
    res.writeHead(status, { "content-type": "application/json" });
    res.end(JSON.stringify(body));
  }
  try {
    if (req.url === "/health") return send({ ok: true });
    const space = String(req.headers["x-workspace"] || "");
    if (!/^[a-f0-9]{64}$/.test(space))
      return send({ detail: "Session required" }, 401);
    let data = "";
    for await (const part of req) data += part;
    const body = JSON.parse(data || "{}");
    const all = history(space);
    if (req.url === "/list")
      return send({
        samples,
        history: all,
        counts: Object.fromEntries(
          db
            .prepare("SELECT * FROM counts WHERE space=?")
            .all(space)
            .map((r) => [r.kind, r.n]),
        ),
      });
    if (req.url === "/draft") {
      const input = RequestData.parse(body);
      const context = all.find(
        (h) => h.mail.thread && h.mail.thread === input.mail.thread && h.sent,
      );
      const short =
        all.filter((h) => h.reason === "Too long" && h.decision === "Approve")
          .length >= 2;
      const result = await draft(
        input,
        {
          "content-type": "application/json",
          "x-workspace": space,
          "x-live": String(req.headers["x-live"]),
          "x-admin": String(req.headers["x-admin"] || ""),
        },
        String(context?.sent || ""),
        short,
      );
      const id = randomUUID();
      db.prepare(
        "INSERT INTO drafts(space,id,mail,body,created,kind) VALUES(?,?,?,?,?,?)",
      ).run(
        space,
        id,
        result.mail.id,
        JSON.stringify(result),
        Date.now(),
        result.kind,
      );
      return send({ ...result, id });
    }
    if (req.url === "/review") {
      const review = Review.parse(body);
      db.exec("BEGIN IMMEDIATE");
      try {
        const row = db
          .prepare("SELECT *,rowid FROM drafts WHERE space=? AND id=?")
          .get(space, review.id);
        if (
          !row ||
          row.decision ||
          db
            .prepare("SELECT 1 FROM deliveries WHERE space=? AND mail=?")
            .get(space, row.mail) ||
          db
            .prepare(
              "SELECT 1 FROM drafts WHERE space=? AND mail=? AND rowid>?",
            )
            .get(space, row.mail, row.rowid)
        ) {
          db.exec("ROLLBACK");
          return send(
            { detail: "Already processed or superseded. Refresh the thread." },
            409,
          );
        }
        const d: Draft = JSON.parse(String(row.body));
        const count = Number(
          db
            .prepare("SELECT n FROM counts WHERE space=? AND kind=?")
            .get(space, d.kind)?.n || 0,
        );
        const n = streak(
          count,
          review.decision,
          d.text,
          review.text,
          d.eligible,
        );
        if (["Approve", "Replace"].includes(review.decision))
          db.prepare("INSERT INTO deliveries VALUES(?,?)").run(space, row.mail);
        db.prepare("INSERT OR REPLACE INTO counts VALUES(?,?,?)").run(
          space,
          d.kind,
          n,
        );
        db.prepare(
          "UPDATE drafts SET decision=?,sent=?,reason=?,reviewed=? WHERE id=?",
        ).run(
          review.decision,
          review.text,
          review.reason,
          Date.now(),
          review.id,
        );
        db.exec("COMMIT");
        return send({
          streak: n,
          eligible: n >= 20 && d.eligible,
          simulated: true,
        });
      } catch (e) {
        db.exec("ROLLBACK");
        throw e;
      }
    }
    send({ detail: "Unknown operation" }, 404);
  } catch (e) {
    if (e instanceof ZodError || e instanceof SyntaxError)
      return send({ detail: "Check email fields" }, 422);
    send(
      { detail: "Draft unavailable. Check knowledge and model availability." },
      503,
    );
  }
}).listen(Number(process.env.INBOX_PORT || 8101), "127.0.0.1");
