import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import cors from "cors";
import express from "express";
import { config, ROOT_DIR } from "./config.js";
import { askAssistant } from "./gemini.js";

const app = express();
app.use(cors());
app.use(express.json());

interface ArticleSummary {
  slug: string;
  title: string;
  articleUrl: string;
  updatedAt: string;
}

function parseArticleSummary(slug: string, content: string): ArticleSummary {
  const titleMatch = content.match(/^#\s+(.+)$/m);
  const urlMatch = content.match(/^Article URL:\s*(.+)$/m);
  const updatedMatch = content.match(/^Last Updated:\s*(.+)$/m);
  return {
    slug,
    title: titleMatch?.[1]?.trim() || slug,
    articleUrl: urlMatch?.[1]?.trim() || "",
    updatedAt: updatedMatch?.[1]?.trim() || "",
  };
}

function resolvePythonExecutable(): string {
  const winVenv = path.join(ROOT_DIR, ".venv", "Scripts", "python.exe");
  if (fs.existsSync(winVenv)) return winVenv;
  const unixVenv = path.join(ROOT_DIR, ".venv", "bin", "python");
  if (fs.existsSync(unixVenv)) return unixVenv;
  return "python";
}

app.get("/api/health", (_req, res) => {
  res.json({
    ok: true,
    hasApiKey: Boolean(config.apiKey),
    model: config.geminiModel,
    storeDisplayName: config.storeDisplayName,
  });
});

function readJsonFile<T>(filePath: string): T | null {
  if (!fs.existsSync(filePath)) return null;
  try {
    return JSON.parse(fs.readFileSync(filePath, "utf-8")) as T;
  } catch (err) {
    console.warn(`Failed to parse JSON file ${filePath}:`, err);
    return null;
  }
}

app.get("/api/status", (_req, res) => {
  const lastRun = readJsonFile<Record<string, unknown>>(config.lastRunFile);
  const state = readJsonFile<{ store_name?: string; articles?: Record<string, unknown> }>(
    config.stateFile
  );

  const stateSummary = {
    storeName: state?.store_name ?? config.storeName ?? null,
    articleCount: Object.keys(state?.articles || {}).length,
  };

  res.json({ lastRun, state: stateSummary });
});

app.get("/api/articles", (_req, res) => {
  if (!fs.existsSync(config.outputDir)) {
    res.json({ articles: [] });
    return;
  }

  const files = fs
    .readdirSync(config.outputDir)
    .filter((f) => f.endsWith(".md"))
    .sort();

  const articles = files.map((file) => {
    const slug = file.replace(/\.md$/, "");
    const content = fs.readFileSync(path.join(config.outputDir, file), "utf-8");
    return parseArticleSummary(slug, content);
  });

  res.json({ articles });
});

app.get("/api/articles/:slug", (req, res) => {
  const safeSlug = path.basename(req.params.slug);
  const filePath = path.join(config.outputDir, `${safeSlug}.md`);
  if (!fs.existsSync(filePath)) {
    res.status(404).json({ error: "Article not found" });
    return;
  }
  const content = fs.readFileSync(filePath, "utf-8");
  res.json({
    ...parseArticleSummary(safeSlug, content),
    markdown: content,
  });
});

app.post("/api/chat", async (req, res) => {
  const message = typeof req.body?.message === "string" ? req.body.message.trim() : "";
  if (!message) {
    res.status(400).json({ error: "Field 'message' is required." });
    return;
  }

  try {
    const result = await askAssistant(message);
    res.json(result);
  } catch (err) {
    const detail = err instanceof Error ? err.message : "Failed to query assistant.";
    res.status(500).json({ error: detail });
  }
});

let syncInFlight = false;

app.post("/api/sync", (req, res) => {
  if (syncInFlight) {
    res.status(409).json({ error: "A sync job is already running." });
    return;
  }

  const dryRun = Boolean(req.body?.dryRun);
  const pythonBin = resolvePythonExecutable();
  const args = [path.join(ROOT_DIR, "main.py")];
  if (dryRun) args.push("--dry-run");

  syncInFlight = true;
  const child = spawn(pythonBin, args, {
    cwd: ROOT_DIR,
    env: process.env,
  });

  let logs = "";
  child.stdout.on("data", (chunk) => {
    logs += chunk.toString();
  });
  child.stderr.on("data", (chunk) => {
    logs += chunk.toString();
  });

  child.on("close", (code) => {
    syncInFlight = false;
    const summary = readJsonFile<Record<string, unknown>>(config.lastRunFile);

    if (code !== 0) {
      res.status(500).json({ error: `Sync exited with code ${code}`, logs, summary });
      return;
    }
    res.json({ ok: true, summary, logs });
  });
});

app.listen(config.port, () => {
  console.log(`Express backend listening on http://localhost:${config.port}`);
});
