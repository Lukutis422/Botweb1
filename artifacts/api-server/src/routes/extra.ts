import { Router, type IRouter, type Request, type Response } from "express";
import OpenAI from "openai";
import { anthropic } from "@workspace/integrations-anthropic-ai";

const router: IRouter = Router();

const openai = new OpenAI({
  apiKey: process.env["AI_INTEGRATIONS_OPENAI_API_KEY"]!,
  baseURL: process.env["AI_INTEGRATIONS_OPENAI_BASE_URL"]!,
});

function bodyText(req: Request): string {
  if (typeof req.body === "string") return req.body;
  if (Buffer.isBuffer(req.body)) return req.body.toString("utf8");
  if (req.body && typeof req.body === "object") {
    return req.body.prompt || req.body.description || "";
  }
  return "";
}

router.post("/imagine", async (req: Request, res: Response) => {
  const prompt = bodyText(req).trim();
  if (!prompt) {
    res.status(400).type("text/plain").send("prompt required");
    return;
  }
  try {
    const result = await openai.images.generate({
      model: "gpt-image-1",
      prompt,
      size: "1024x1024",
      n: 1,
    });
    const b64 = result.data?.[0]?.b64_json;
    if (!b64) {
      res.status(500).json({ error: "no image returned" });
      return;
    }
    res.type("image/png").send(Buffer.from(b64, "base64"));
  } catch (err) {
    req.log.error({ err }, "imagine failed");
    res.status(500).json({ error: "image generation failed" });
  }
});

const BOTCODE_SYSTEM = `You are an expert Discord bot developer.
Generate complete, runnable discord.py (v2.4+) Python code based on the user's description.
Rules:
- Output ONLY a single self-contained Python file. No commentary.
- Use modern slash commands via app_commands and CommandTree.
- Read the bot token from the DISCORD_BOT_TOKEN environment variable.
- Include intents = discord.Intents.default(); add Intents.message_content = True only if needed.
- Sync slash commands in on_ready.
- Add a brief module docstring at the top describing what the bot does.
- No external dependencies beyond discord.py and the Python standard library unless absolutely necessary.`;

router.post("/botcode", async (req: Request, res: Response) => {
  const prompt = bodyText(req).trim();
  if (!prompt) {
    res.status(400).type("text/plain").send("prompt required");
    return;
  }
  try {
    const message = await anthropic.messages.create({
      model: "claude-sonnet-4-6",
      max_tokens: 8192,
      system: BOTCODE_SYSTEM,
      messages: [{ role: "user", content: prompt }],
    });
    const block = message.content.find((b) => b.type === "text");
    let text = block && block.type === "text" ? block.text : "";
    const fence = text.match(/```(?:python|py)?\s*\n?([\s\S]*?)```/i);
    if (fence && fence[1]) text = fence[1];
    res.type("text/plain; charset=utf-8").send(text.trim());
  } catch (err) {
    req.log.error({ err }, "botcode failed");
    res.status(500).type("text/plain").send("bot code generation failed");
  }
});

export default router;
