import { ChatWidget } from "./components/ChatWidget";
import { SyncPanel } from "./components/SyncPanel";

export default function App() {
  return (
    <div className="app-shell">
      <main className="layout">
        <SyncPanel />
        <ChatWidget />
      </main>
    </div>
  );
}
