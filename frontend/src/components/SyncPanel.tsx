import { useEffect, useState } from "react";
import { ArticleSummary, fetchArticles, fetchStatus, StatusResponse, triggerSync } from "../api";

export function SyncPanel() {
  const [status, setStatus] = useState<StatusResponse | null>(null);
  const [articles, setArticles] = useState<ArticleSummary[]>([]);
  const [syncing, setSyncing] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [query, setQuery] = useState("");

  async function refresh() {
    try {
      const [s, a] = await Promise.all([fetchStatus(), fetchArticles()]);
      setStatus(s);
      setArticles(a);
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "Failed to refresh");
    }
  }

  useEffect(() => {
    void refresh();
  }, []);

  async function handleSync(dryRun: boolean) {
    setSyncing(true);
    setFeedback(null);
    try {
      const res = await triggerSync(dryRun);
      await refresh();
      if (res.summary) {
        setFeedback(
          `${dryRun ? "Dry-run" : "Sync"} done: added=${res.summary.added}, updated=${res.summary.updated}, skipped=${res.summary.skipped}, chunks=${res.summary.chunks_embedded}`
        );
      }
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "Sync failed");
    } finally {
      setSyncing(false);
    }
  }

  const filtered = articles.filter((a) =>
    a.title.toLowerCase().includes(query.trim().toLowerCase())
  );

  const lastRun = status?.lastRun;

  return (
    <aside className="sync-panel">
      <div className="panel-header">
        <div>
          <h3>Knowledge Base Sync</h3>
          <p className="panel-sub">Python Scraper → Gemini File Search</p>
        </div>
        <div className="panel-actions">
          <button type="button" className="btn-secondary" onClick={() => void handleSync(true)} disabled={syncing}>
            {syncing ? "Running..." : "Dry-Run"}
          </button>
          <button type="button" className="btn-primary" onClick={() => void handleSync(false)} disabled={syncing}>
            {syncing ? "Syncing..." : "Sync Now"}
          </button>
        </div>
      </div>

      {feedback && <div className="feedback-banner">{feedback}</div>}

      <div className="metrics-grid">
        <div className="metric-box">
          <span className="metric-label">Scraped</span>
          <strong className="metric-val">{lastRun?.total_scraped ?? articles.length}</strong>
        </div>
        <div className="metric-box">
          <span className="metric-label">Added</span>
          <strong className="metric-val ok">{lastRun?.added ?? 0}</strong>
        </div>
        <div className="metric-box">
          <span className="metric-label">Updated</span>
          <strong className="metric-val warn">{lastRun?.updated ?? 0}</strong>
        </div>
        <div className="metric-box">
          <span className="metric-label">Skipped</span>
          <strong className="metric-val">{lastRun?.skipped ?? 0}</strong>
        </div>
        <div className="metric-box">
          <span className="metric-label">Chunks</span>
          <strong className="metric-val">{lastRun?.chunks_embedded ?? 0}</strong>
        </div>
        <div className="metric-box">
          <span className="metric-label">Indexed</span>
          <strong className="metric-val">{status?.state.articleCount ?? 0}</strong>
        </div>
      </div>

      <div className="articles-section">
        <div className="articles-header">
          <h4>Markdown Articles ({filtered.length})</h4>
          <input
            type="search"
            className="search-input"
            placeholder="Filter articles..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        <ul className="articles-list">
          {filtered.length === 0 ? (
            <li className="empty-state">No scraped articles yet. Click Dry-Run or Sync Now.</li>
          ) : (
            filtered.map((art) => (
              <li key={art.slug} className="article-item">
                <a href={art.articleUrl || "#"} target="_blank" rel="noreferrer">
                  {art.title}
                </a>
                <span className="article-slug">{art.slug}.md</span>
              </li>
            ))
          )}
        </ul>
      </div>
    </aside>
  );
}
