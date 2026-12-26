import fs from "node:fs";
import { GoogleGenAI } from "@google/genai";
import { config, SYSTEM_PROMPT } from "./config.js";

export interface ChatResponse {
  answer: string;
  citations: string[];
  storeName: string;
}

let cachedStoreName: string | undefined = config.storeName;

function readStoreNameFromState(): string | undefined {
  try {
    if (!fs.existsSync(config.stateFile)) return undefined;
    const raw = JSON.parse(fs.readFileSync(config.stateFile, "utf-8"));
    return typeof raw.store_name === "string" && raw.store_name ? raw.store_name : undefined;
  } catch {
    return undefined;
  }
}

async function resolveStoreName(ai: GoogleGenAI): Promise<string> {
  if (cachedStoreName) return cachedStoreName;

  const fromState = readStoreNameFromState();
  if (fromState) {
    cachedStoreName = fromState;
    return fromState;
  }

  const pager = await ai.fileSearchStores.list();
  for await (const store of pager) {
    if (store.displayName === config.storeDisplayName && store.name) {
      cachedStoreName = store.name;
      return store.name;
    }
  }

  throw new Error(
    `Gemini File Search Store "${config.storeDisplayName}" not found. Run "python main.py" first to upload docs.`
  );
}

export function extractArticleUrls(text: string): string[] {
  const urls = new Set<string>();
  const articleUrlRegex = /Article URL:\s*(https?:\/\/[^\s)>"']+)/gi;
  let match: RegExpExecArray | null;
  while ((match = articleUrlRegex.exec(text)) !== null) {
    urls.add(match[1].replace(/[.,;]+$/, ""));
  }
  if (urls.size === 0) {
    const anySupportUrlRegex = /(https?:\/\/support\.optisigns\.com\/[^\s)>"']+)/gi;
    while ((match = anySupportUrlRegex.exec(text)) !== null) {
      urls.add(match[1].replace(/[.,;]+$/, ""));
    }
  }
  return Array.from(urls).slice(0, 3);
}

export async function askAssistant(question: string): Promise<ChatResponse> {
  if (!config.apiKey) {
    throw new Error("Missing GEMINI_API_KEY (or API_KEY) in .env");
  }

  const ai = new GoogleGenAI({ apiKey: config.apiKey });
  const storeName = await resolveStoreName(ai);

  const response = await ai.models.generateContent({
    model: config.geminiModel,
    contents: question,
    config: {
      systemInstruction: SYSTEM_PROMPT,
      temperature: 0.2,
      tools: [
        {
          fileSearch: {
            fileSearchStoreNames: [storeName],
          },
        },
      ],
    },
  });

  const answer = response.text?.trim() || "I could not find relevant information in the uploaded docs.";
  return {
    answer,
    citations: extractArticleUrls(answer),
    storeName,
  };
}
