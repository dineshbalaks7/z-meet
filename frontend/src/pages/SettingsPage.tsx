import {
  Database,
  Monitor,
  Moon,
  RefreshCw,
  ShieldCheck,
  Sun,
} from "lucide-react";
import { Button } from "../components/ui/Button";
import {
  ErrorState,
  Loading,
  StatusBadge,
} from "../components/ui/Primitives";
import { env } from "../config/env";
import { useRead } from "../hooks/useRead";
import { useApiStatus } from "../providers/ApiStatusProvider";
import { useTheme } from "../providers/ThemeProvider";
import type { Theme } from "../providers/ThemeProvider";
import { getRagHealth } from "../services/zmeet";

export function SettingsPage() {
  const { theme, setTheme } = useTheme();
  const { status, message, refresh } = useApiStatus();
  const rag = useRead(getRagHealth);

  return (
    <div className="settings-page">
      <header className="page-intro compact">
        <span className="eyebrow">MAKE A LITTLE ROOM FOR YOURSELF</span>
        <h1>
          A workspace
          <br />
          <em>that feels like yours.</em>
        </h1>
        <p>Personal preferences and a clear view of your connection.</p>
      </header>
      <section className="settings-section">
        <div>
          <span className="eyebrow">APPEARANCE</span>
          <h2>Choose your light.</h2>
          <p className="muted">Saved on this browser, just for you.</p>
        </div>
        <div className="theme-options" role="group" aria-label="Color theme">
          {[
            { id: "light", title: "Light", icon: Sun },
            { id: "dark", title: "Dark", icon: Moon },
            { id: "system", title: "System", icon: Monitor },
          ].map(({ id, title, icon: Icon }) => (
            <button
              type="button"
              key={id}
              aria-pressed={theme === id}
              className={theme === id ? "selected" : ""}
              onClick={() => setTheme(id as Theme)}
            >
              <span className={`theme-swatch theme-${id}`} aria-hidden="true">
                <i />
                <i />
                <i />
              </span>
              <span>
                <Icon size={15} aria-hidden="true" />
                {title}
              </span>
            </button>
          ))}
        </div>
      </section>
      <section className="settings-section">
        <div>
          <span className="eyebrow">CONNECTION</span>
          <h2>Connected to your work.</h2>
          <p className="muted">
            Health checks are read-only and never call a model.
          </p>
        </div>
        <div className="connection-settings">
          <div>
            <h3>Backend API</h3>
            <StatusBadge
              value={
                status === "online"
                  ? "completed"
                  : status === "checking"
                    ? "processing"
                    : "failed"
              }
            >
              {status === "online"
                ? "Connected"
                : status === "checking"
                  ? "Checking"
                  : "Offline"}
            </StatusBadge>
          </div>
          <code>{env.apiBaseUrl}</code>
          <p className="small muted" role="status">
            {message}
          </p>
          <Button
            variant="secondary"
            onClick={refresh}
            disabled={status === "checking"}
          >
            <RefreshCw size={14} aria-hidden="true" />
            Check connection
          </Button>
        </div>
      </section>
      <section className="settings-section">
        <div>
          <span className="eyebrow">MEETING KNOWLEDGE</span>
          <h2>The tools behind the clarity.</h2>
          <p className="muted">
            Configuration status only. Provider keys stay on the backend.
          </p>
        </div>
        <div className="provider-settings">
          {rag.loading ? (
            <Loading>Reading configuration…</Loading>
          ) : rag.error ? (
            <ErrorState compact error={rag.error} retry={rag.refresh} />
          ) : rag.data ? (
            <>
              <div>
                <span>Hosted embeddings</span>
                <strong>
                  {String(rag.data.embedding_model || "Not reported")}
                  {rag.data.embedding_dimension != null
                    ? ` (${String(rag.data.embedding_dimension)}d)`
                    : ""}
                </strong>
                <StatusBadge
                  value={rag.data.gemini_configured ? "completed" : "pending"}
                >
                  {rag.data.gemini_configured
                    ? "Configured"
                    : "Key not configured"}
                </StatusBadge>
              </div>
              <div>
                <span>
                  <Database size={14} aria-hidden="true" />
                  Qdrant
                </span>
                <strong>{String(rag.data.collection || "Not reported")}</strong>
                <StatusBadge
                  value={rag.data.qdrant_configured ? "completed" : "pending"}
                >
                  {rag.data.qdrant_configured
                    ? "Configured"
                    : "Not configured"}
                </StatusBadge>
              </div>
              <div>
                <span>Keyword retrieval</span>
                <strong>
                  {rag.data.keyword_backend === "sqlite_fts5_bm25"
                    ? "Persistent BM25"
                    : String(rag.data.keyword_backend || "Not reported")}
                </strong>
              </div>
              <p className="small muted">
                These checks do not verify provider keys, make embeddings, or
                send an AI question.
              </p>
              <Button variant="secondary" onClick={rag.refresh}>
                <RefreshCw size={14} aria-hidden="true" />
                Refresh configuration
              </Button>
            </>
          ) : null}
        </div>
      </section>
      <div className="local-workspace-note">
        <ShieldCheck size={20} aria-hidden="true" />
        <div>
          <h3>A personal development workspace</h3>
          <p>
            There is no sign-in or account system in this backend. Recent
            meeting links and completed transcription responses may be saved in
            this browser; conversation history stays in this browser tab. Use
            this setup for your authorized local work.
          </p>
        </div>
      </div>
    </div>
  );
}
