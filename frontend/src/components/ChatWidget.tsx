import { FormEvent, ReactNode, useRef, useState } from "react";
import { sendChatMessage } from "../api";

interface Message {
  id: string;
  role: "bot" | "user";
  text: string;
  citations?: string[];
  error?: boolean;
}

const SAMPLE_QUESTIONS = [
  "How do I add a YouTube video?",
  "How do I restore deleted content from Trash?",
  "How do I display Grafana dashboards?",
];

function renderInlineMarkdown(text: string): ReactNode[] {
  const tokenRegex =
    /(\[[^\]]+\]\(https?:\/\/[^\s)]+\)|\*\*[^*]+\*\*|`[^`]+`|https?:\/\/[^\s<>"')]+)/g;
  const nodes: ReactNode[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  let key = 0;

  while ((match = tokenRegex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(text.slice(lastIndex, match.index));
    }

    const token = match[0];
    if (token.startsWith("[")) {
      const linkMatch = token.match(/^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/);
      if (linkMatch) {
        nodes.push(
          <a key={key++} href={linkMatch[2]} target="_blank" rel="noreferrer" className="md-link">
            {linkMatch[1]}
          </a>
        );
      } else {
        nodes.push(token);
      }
    } else if (token.startsWith("**") && token.endsWith("**")) {
      nodes.push(<strong key={key++}>{token.slice(2, -2)}</strong>);
    } else if (token.startsWith("`") && token.endsWith("`")) {
      nodes.push(
        <code key={key++} className="md-code">
          {token.slice(1, -1)}
        </code>
      );
    } else if (/^https?:\/\//.test(token)) {
      const cleanUrl = token.replace(/[.,;]+$/, "");
      const trailing = token.slice(cleanUrl.length);
      nodes.push(
        <a key={key++} href={cleanUrl} target="_blank" rel="noreferrer" className="md-link">
          {cleanUrl}
        </a>
      );
      if (trailing) nodes.push(trailing);
    } else {
      nodes.push(token);
    }

    lastIndex = match.index + token.length;
  }

  if (lastIndex < text.length) {
    nodes.push(text.slice(lastIndex));
  }
  return nodes;
}

function FormattedMessage({ text }: { text: string }) {
  const lines = text.replace(/\r\n/g, "\n").split("\n");
  const blocks: ReactNode[] = [];
  let listItems: string[] = [];
  let blockKey = 0;

  const flushList = () => {
    if (listItems.length === 0) return;
    blocks.push(
      <ul key={`ul-${blockKey++}`} className="md-list">
        {listItems.map((item, idx) => (
          <li key={idx}>{renderInlineMarkdown(item)}</li>
        ))}
      </ul>
    );
    listItems = [];
  };

  for (const rawLine of lines) {
    const line = rawLine.trim();
    const bulletMatch = line.match(/^(?:[*•-]|\d+\.)\s+(.+)$/);

    if (bulletMatch) {
      listItems.push(bulletMatch[1]);
      continue;
    }

    flushList();
    if (!line) continue;

    blocks.push(
      <p key={`p-${blockKey++}`} className="md-paragraph">
        {renderInlineMarkdown(line)}
      </p>
    );
  }

  flushList();
  return <div className="msg-text">{blocks}</div>;
}

export function ChatWidget() {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "welcome",
      role: "bot",
      text: "Hi, I'm OptiBot, here to help with OptiSigns questions using our indexed support docs.",
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  async function submitQuestion(question: string) {
    const trimmed = question.trim();
    if (!trimmed || loading) return;

    const userMsg: Message = { id: `u-${Date.now()}`, role: "user", text: trimmed };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      const res = await sendChatMessage(trimmed);
      setMessages((prev) => [
        ...prev,
        {
          id: `b-${Date.now()}`,
          role: "bot",
          text: res.answer,
          citations: res.citations,
        },
      ]);
    } catch (err) {
      const errText = err instanceof Error ? err.message : "Unable to reach assistant.";
      setMessages((prev) => [
        ...prev,
        { id: `e-${Date.now()}`, role: "bot", text: errText, error: true },
      ]);
    } finally {
      setLoading(false);
      setTimeout(() => bottomRef.current?.scrollIntoView({ behavior: "smooth" }), 50);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    void submitQuestion(input);
  }

  return (
    <section className="chat-card">
      <header className="chat-header">
        <div>
          <h2 className="chat-title">OptiBot Support Assistant</h2>
          <p className="chat-subtitle">Grounded in Gemini File Search Store</p>
        </div>
        <span className="status-pill">Online</span>
      </header>

      <div className="chat-messages">
        {messages.map((msg) => (
          <div key={msg.id} className={`msg-row ${msg.role}`}>
            <div className={`msg-bubble ${msg.role} ${msg.error ? "error" : ""}`}>
              {msg.role === "bot" && !msg.error ? (
                <FormattedMessage text={msg.text} />
              ) : (
                <div className="msg-text">{msg.text}</div>
              )}
              {msg.citations && msg.citations.length > 0 && (
                <div className="citations">
                  <div className="citations-label">Cited Articles</div>
                  {msg.citations.map((url) => (
                    <a key={url} href={url} target="_blank" rel="noreferrer" className="citation-link">
                      {url}
                    </a>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}

        {messages.length === 1 && (
          <div className="quick-prompts">
            <div className="quick-prompts-title">Common questions</div>
            <div className="quick-prompts-list">
              {SAMPLE_QUESTIONS.map((q) => (
                <button
                  key={q}
                  type="button"
                  className="prompt-chip"
                  onClick={() => void submitQuestion(q)}
                  disabled={loading}
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {loading && (
          <div className="msg-row bot">
            <div className="msg-bubble bot typing">Searching docs...</div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <form className="chat-input-bar" onSubmit={handleSubmit}>
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Type your message here..."
          disabled={loading}
        />
        <button type="submit" disabled={loading || !input.trim()}>
          Send
        </button>
      </form>
    </section>
  );
}
