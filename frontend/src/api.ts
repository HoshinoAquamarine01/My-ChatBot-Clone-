export interface ChatApiResponse {
  answer: string;
  citations: string[];
  storeName: string;
}

export interface LastRunSummary {
  started_at: string;
  finished_at: string;
  dry_run: boolean;
  store_name: string | null;
  total_scraped: number;
  added: number;
  updated: number;
  skipped: number;
  files_uploaded: number;
  chunks_embedded: number;
}

export interface StatusResponse {
  lastRun: LastRunSummary | null;
  state: {
    storeName: string | null;
    articleCount: number;
  };
}

export interface ArticleSummary {
  slug: string;
  title: string;
  articleUrl: string;
  updatedAt: string;
}

export async function sendChatMessage(message: string): Promise<ChatApiResponse> {
  const res = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error || "Chat request failed");
  }
  return data;
}

export async function fetchStatus(): Promise<StatusResponse> {
  const res = await fetch("/api/status");
  if (!res.ok) throw new Error("Failed to load sync status");
  return res.json();
}

export async function fetchArticles(): Promise<ArticleSummary[]> {
  const res = await fetch("/api/articles");
  if (!res.ok) throw new Error("Failed to load articles");
  const data = await res.json();
  return data.articles || [];
}

export async function triggerSync(dryRun: boolean): Promise<{ summary: LastRunSummary | null; logs: string }> {
  const res = await fetch("/api/sync", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ dryRun }),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error || "Sync failed");
  }
  return data;
}
