import path from "node:path";
import { fileURLToPath } from "node:url";
import dotenv from "dotenv";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// Repo root is two levels up from backend/src
export const ROOT_DIR = path.resolve(__dirname, "..", "..");

dotenv.config({ path: path.join(ROOT_DIR, ".env") });

export const SYSTEM_PROMPT = `You are OptiBot, the customer-support bot for OptiSigns.com.
• Tone: helpful, factual, concise.
• Only answer using the uploaded docs.
• Max 5 bullet points; else link to the doc.
• Cite up to 3 "Article URL:" lines per reply.`;

export const config = {
  port: Number(process.env.PORT || 4000),
  apiKey: (process.env.GEMINI_API_KEY || process.env.API_KEY || "").trim(),
  storeDisplayName: (process.env.GEMINI_STORE_DISPLAY_NAME || "kb-support-docs").trim(),
  storeName: (process.env.GEMINI_STORE_NAME || "").trim() || undefined,
  geminiModel: (process.env.GEMINI_MODEL || "gemini-2.5-flash").trim(),
  outputDir: path.resolve(ROOT_DIR, process.env.OUTPUT_DIR || "data/articles"),
  stateFile: path.resolve(ROOT_DIR, process.env.STATE_FILE || "data/state.json"),
  lastRunFile: path.resolve(ROOT_DIR, process.env.LAST_RUN_FILE || "data/last_run.json"),
};
