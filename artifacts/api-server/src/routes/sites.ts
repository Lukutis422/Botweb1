import { Router, type IRouter, type Request, type Response } from "express";
import { eq } from "drizzle-orm";
import { db, sitesTable } from "@workspace/db";
import { anthropic } from "@workspace/integrations-anthropic-ai";

const router: IRouter = Router();

function genId(): string {
  return Math.random().toString(36).slice(2, 10);
}

function publicBase(req: Request): string {
  const envDomain = (process.env["PUBLIC_BASE_URL"] || "").trim();
  if (envDomain) return envDomain.replace(/\/+$/, "");

  const replitDomains = (process.env["REPLIT_DOMAINS"] || "").split(",")[0]?.trim();
  if (replitDomains) return `https://${replitDomains}`;

  const replitDev = (process.env["REPLIT_DEV_DOMAIN"] || "").trim();
  if (replitDev) return `https://${replitDev}`;

  const xfProto = (req.headers["x-forwarded-proto"] as string | undefined)?.split(",")[0];
  const xfHost = req.headers["x-forwarded-host"] as string | undefined;
  const proto = xfProto || req.protocol;
  const host = xfHost || req.get("host") || "";
  return `${proto}://${host}`;
}

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function extractHtml(text: string): string {
  const fence = text.match(/```(?:html)?\s*\n?([\s\S]*?)```/i);
  if (fence && fence[1]) return fence[1].trim();
  const idx = text.toLowerCase().indexOf("<!doctype");
  if (idx !== -1) return text.slice(idx).trim();
  const htmlIdx = text.toLowerCase().indexOf("<html");
  if (htmlIdx !== -1) return text.slice(htmlIdx).trim();
  return text.trim();
}

const SYSTEM_PROMPT = `You are an expert front-end designer.
Generate a complete, single-file, production-quality static website based on the user's description.
Rules:
- Output ONLY a single self-contained HTML document. No commentary, no markdown fences.
- Must start with <!DOCTYPE html>.
- Inline all CSS in a <style> tag and any JS in <script> tags. No external assets except images from https://images.unsplash.com or https://picsum.photos.
- Make it visually beautiful, modern, responsive, and accessible.
- Use semantic HTML, real copy (no Lorem Ipsum), and a coherent color palette.`;

router.post("/generate", async (req: Request, res: Response) => {
  try {
    let prompt = "";
    if (typeof req.body === "string") prompt = req.body;
    else if (Buffer.isBuffer(req.body)) prompt = req.body.toString("utf8");
    else if (req.body && typeof req.body === "object") {
      prompt = req.body.prompt || req.body.description || JSON.stringify(req.body);
    }
    prompt = (prompt || "").trim();
    if (!prompt) {
      res.status(400).type("text/plain").send("Prompt is required");
      return;
    }

    const message = await anthropic.messages.create({
      model: "claude-sonnet-4-6",
      max_tokens: 8192,
      system: SYSTEM_PROMPT,
      messages: [{ role: "user", content: prompt }],
    });

    const block = message.content.find((b) => b.type === "text");
    const raw = block && block.type === "text" ? block.text : "";
    const html = extractHtml(raw);

    res.type("text/html; charset=utf-8").send(html);
  } catch (err) {
    req.log.error({ err }, "generate failed");
    res.status(500).type("text/plain").send("Generation failed");
  }
});

router.post("/upload", async (req: Request, res: Response) => {
  try {
    let html = "";
    if (typeof req.body === "string") html = req.body;
    else if (Buffer.isBuffer(req.body)) html = req.body.toString("utf8");
    else if (req.body && typeof req.body === "object") {
      html = req.body.html || req.body.code || "";
    }
    html = (html || "").trim();
    if (!html) {
      res.status(400).json({ error: "html body required" });
      return;
    }

    const id = genId();
    await db.insert(sitesTable).values({ id, html });

    const base = publicBase(req);
    res.json({
      id,
      url: `${base}/api/sites/${id}`,
      edit: `${base}/api/sites/${id}/edit`,
    });
  } catch (err) {
    req.log.error({ err }, "upload failed");
    res.status(500).json({ error: "upload failed" });
  }
});

router.get("/sites/:id", async (req: Request, res: Response) => {
  const id = String(req.params["id"]);
  const rows = await db.select().from(sitesTable).where(eq(sitesTable.id, id)).limit(1);
  const site = rows[0];
  if (!site) {
    res.status(404).type("text/html").send("<h1>Site not found</h1>");
    return;
  }
  res.type("text/html; charset=utf-8").send(site.html);
});

router.get("/sites/:id/edit", async (req: Request, res: Response) => {
  const id = String(req.params["id"]);
  const rows = await db.select().from(sitesTable).where(eq(sitesTable.id, id)).limit(1);
  const site = rows[0];
  if (!site) {
    res.status(404).type("text/html").send("<h1>Site not found</h1>");
    return;
  }
  const base = publicBase(req);
  const viewUrl = `${base}/api/sites/${id}`;
  const saveUrl = `${base}/api/sites/${id}`;
  const editor = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Edit ${escapeHtml(id)}</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  html,body { margin:0; height:100%; background:#0b0d10; color:#e7eaf0; font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
  header { display:flex; align-items:center; justify-content:space-between; padding:10px 16px; border-bottom:1px solid #1f242b; background:#0f1318; position:sticky; top:0; z-index:2; }
  header h1 { font-size:14px; margin:0; font-weight:600; letter-spacing:.02em; color:#cbd2dc; }
  header .actions { display:flex; gap:8px; align-items:center; }
  header a, header button { font:inherit; font-size:13px; padding:8px 14px; border-radius:8px; border:1px solid #232a33; background:#151a21; color:#e7eaf0; cursor:pointer; text-decoration:none; }
  header button.primary { background:#3b82f6; border-color:#3b82f6; color:#fff; }
  header button.primary:hover { background:#2563eb; }
  header button:disabled { opacity:.6; cursor:default; }
  .status { font-size:12px; color:#8a94a6; min-width:90px; text-align:right; }
  main { display:grid; grid-template-columns: 1fr 1fr; height: calc(100vh - 49px); }
  textarea { width:100%; height:100%; resize:none; border:0; outline:0; padding:16px; background:#0b0d10; color:#e7eaf0; font:13px/1.55 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; border-right:1px solid #1f242b; tab-size:2; }
  iframe { width:100%; height:100%; border:0; background:#fff; }
  @media (max-width: 800px) { main { grid-template-columns: 1fr; grid-template-rows: 1fr 1fr; } textarea { border-right:0; border-bottom:1px solid #1f242b; } }
</style>
</head>
<body>
<header>
  <h1>webcreator · editor · ${escapeHtml(id)}</h1>
  <div class="actions">
    <span class="status" id="status">ready</span>
    <a href="${escapeHtml(viewUrl)}" target="_blank" rel="noopener">Open</a>
    <button id="reload">Refresh preview</button>
    <button id="save" class="primary">Save</button>
  </div>
</header>
<main>
  <textarea id="code" spellcheck="false"></textarea>
  <iframe id="preview" sandbox="allow-scripts allow-forms allow-popups"></iframe>
</main>
<script>
  const initial = ${JSON.stringify(site.html)};
  const code = document.getElementById('code');
  const preview = document.getElementById('preview');
  const status = document.getElementById('status');
  const saveBtn = document.getElementById('save');
  const reloadBtn = document.getElementById('reload');
  code.value = initial;
  function refresh() {
    const blob = new Blob([code.value], { type: 'text/html' });
    preview.src = URL.createObjectURL(blob);
  }
  refresh();
  reloadBtn.addEventListener('click', refresh);
  let dirty = false;
  code.addEventListener('input', () => { dirty = true; status.textContent = 'unsaved'; });
  saveBtn.addEventListener('click', async () => {
    saveBtn.disabled = true;
    status.textContent = 'saving…';
    try {
      const r = await fetch(${JSON.stringify(saveUrl)}, {
        method: 'PUT',
        headers: { 'Content-Type': 'text/html' },
        body: code.value,
      });
      if (!r.ok) throw new Error('HTTP ' + r.status);
      dirty = false;
      status.textContent = 'saved';
      refresh();
    } catch (e) {
      status.textContent = 'save failed';
    } finally {
      saveBtn.disabled = false;
    }
  });
  window.addEventListener('beforeunload', (e) => { if (dirty) { e.preventDefault(); e.returnValue = ''; } });
  code.addEventListener('keydown', (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key === 's') { e.preventDefault(); saveBtn.click(); }
    if (e.key === 'Tab') {
      e.preventDefault();
      const s = code.selectionStart, en = code.selectionEnd;
      code.value = code.value.slice(0, s) + '  ' + code.value.slice(en);
      code.selectionStart = code.selectionEnd = s + 2;
      dirty = true; status.textContent = 'unsaved';
    }
  });
</script>
</body>
</html>`;
  res.type("text/html; charset=utf-8").send(editor);
});

router.put("/sites/:id", async (req: Request, res: Response) => {
  const id = String(req.params["id"]);
  let html = "";
  if (typeof req.body === "string") html = req.body;
  else if (Buffer.isBuffer(req.body)) html = req.body.toString("utf8");
  else if (req.body && typeof req.body === "object") html = req.body.html || "";
  if (!html.trim()) {
    res.status(400).json({ error: "html body required" });
    return;
  }
  const result = await db
    .update(sitesTable)
    .set({ html, updatedAt: new Date() })
    .where(eq(sitesTable.id, id))
    .returning({ id: sitesTable.id });
  if (result.length === 0) {
    res.status(404).json({ error: "not found" });
    return;
  }
  res.json({ ok: true, id });
});

export default router;
