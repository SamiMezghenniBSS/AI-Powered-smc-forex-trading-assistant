import { ArrowDownRight, ArrowRight, ArrowUpRight, Radio, RefreshCw } from "lucide-react";
import type { DashboardState } from "../hooks/useDashboard";
import type { Page } from "../components/Navigation";
import { Badge, EmptyState, ErrorState, formatTime, LoadingState, SectionTitle, directionTone } from "../components/ui";

export default function Overview({
  data,
  onNavigate,
  onOpenSetup,
  onScan,
  scanning,
}: {
  data: DashboardState;
  onNavigate: (page: Page) => void;
  onOpenSetup: (id: string) => void;
  onScan: () => void;
  scanning: boolean;
}) {
  if (data.loading) return <LoadingState />;
  const latest = data.latestScan;
  const monitored = data.watchlist.filter((entry) => entry.enabled).length;

  return (
    <div className="page-stack">
      <SectionTitle
        eyebrow={`${new Intl.DateTimeFormat(undefined, { weekday: "long", month: "long", day: "numeric" }).format(new Date()).toUpperCase()} · MARKET OVERVIEW`}
        title="Market overview."
        action={
          <button className="button button-primary" onClick={onScan} disabled={scanning || !data.scanner?.enabled}>
            <RefreshCw size={15} className={scanning ? "spin" : ""} />
            {scanning ? "Scanning…" : "Run market scan"}
          </button>
        }
      />
      {data.errors.length > 0 && (
        <ErrorState message={`${data.errors.length} live service${data.errors.length > 1 ? "s" : ""} unavailable. Check the backend connection and MT5 terminal.`} onRetry={() => void data.refresh()} />
      )}
      <div className="status-strip">
        <div className="status-main">
          <span className={`connection-orb ${data.mt5?.connected ? "online" : "offline"}`} />
          <div>
            <span className="micro-label">MT5 TERMINAL</span>
            <strong>{data.mt5?.connected ? "Connected" : "Disconnected"}</strong>
          </div>
          <span className="strip-divider" />
          <div className="terminal-copy">
            <span className="micro-label">DATA PROVIDER</span>
            <span>{data.mt5?.terminal_name ?? "No terminal connection"}</span>
          </div>
        </div>
        <div className="scanner-running">
          <Radio size={15} className={data.scanner?.running ? "signal-pulse" : ""} />
          <span>Scanner</span>
          <Badge tone={data.scanner?.running ? "positive" : "neutral"}>
            {data.scanner?.running ? "RUNNING" : data.scanner?.enabled ? "STOPPED" : "DISABLED"}
          </Badge>
        </div>
      </div>
      <div className="metric-grid">
        <Metric label="MONITORED PAIRS" value={String(monitored).padStart(2, "0")} detail="Enabled in your watchlist" />
        <Metric label="SETUPS IN REVIEW" value={String(data.scanner?.active_setups ?? 0).padStart(2, "0")} detail="Awaiting a human decision" />
        <Metric label="LATEST SCAN" value={latest ? formatTime(latest.completed_at) : "—"} detail={latest ? `${latest.results.length} symbols · ${latest.status.toLowerCase()}` : "No scan has completed"} small />
        <Metric label="SCAN INTERVAL" value={data.scanner ? `${data.scanner.interval_minutes}m` : "—"} detail="Configured by backend" />
      </div>

      <div className="content-grid overview-grid">
        <section className="panel">
          <SectionTitle
            eyebrow="LATEST MARKET READ"
            title="Pair snapshot"
            action={<button className="text-button" onClick={() => onNavigate("scanner")}>All pairs <ArrowRight size={14} /></button>}
          />
          {latest?.results.length ? (
            <div className="snapshot-list">
              {latest.results.slice(0, 5).map((item) => {
                const h1 = item.analysis?.timeframes.find((timeframe) => timeframe.role === "INTERMEDIATE");
                const direction = item.analysis?.overview.higher_timeframe_direction;
                const Icon = direction === "BEARISH" ? ArrowDownRight : ArrowUpRight;
                return (
                  <div className="snapshot-row" key={item.symbol}>
                    <span className="pair-code">{item.symbol.slice(0, 3)}<span>/</span>{item.symbol.slice(3)}</span>
                    <Badge tone={directionTone(direction)}>{direction ?? (item.error ? "ERROR" : "—")}</Badge>
                    <div className="snapshot-structure">
                      <span>H4 <b>{direction ?? "—"}</b></span>
                      <span>H1 <b>{h1?.direction ?? "—"}</b></span>
                    </div>
                    {item.setup ? <Badge tone="warning">{item.setup.status}</Badge> : <span className="muted-small">No setup</span>}
                    <Icon className={`trend-icon ${directionTone(direction)}`} size={17} />
                    <span className="snapshot-time">{formatTime(item.analysis?.as_of)}</span>
                  </div>
                );
              })}
            </div>
          ) : (
            <EmptyState title="No scan results yet" detail="Run a scan to see current pair structure." />
          )}
        </section>
        <section className="panel activity-panel">
          <SectionTitle eyebrow="HUMAN REVIEW QUEUE" title="Recent setup activity" />
          {data.setups.length ? (
            <div className="activity-list">
              {data.setups.slice(0, 5).map((setup) => (
                <button className="activity-row" key={setup.id} onClick={() => onOpenSetup(setup.id)}>
                  <span className={`activity-dot ${setup.direction === "LONG" ? "bullish" : "bearish"}`} />
                  <span className="activity-pair">{setup.symbol}</span>
                  <span className={`activity-direction ${setup.direction === "LONG" ? "positive" : "negative"}`}>{setup.direction}</span>
                  <Badge tone={setup.status === "CONFIRMED" ? "positive" : setup.status === "REJECTED" ? "negative" : "warning"}>{setup.status.replace("_", " ")}</Badge>
                  <span className="activity-time">{formatTime(setup.last_seen_at)}</span>
                </button>
              ))}
            </div>
          ) : (
            <EmptyState title="Nothing to review" detail="New candidates will appear here after a scan." />
          )}
        </section>
      </div>
      <div className="notice-strip">
        <ShieldCheckIcon />
        <span><strong>Analysis only.</strong> Setup confirmation is not order execution. Review risk and market evidence independently.</span>
        <button className="text-button" onClick={() => onNavigate("setups")}>Review setups <ArrowRight size={14} /></button>
      </div>
    </div>
  );
}

function Metric({ label, value, detail, small = false }: { label: string; value: string; detail: string; small?: boolean }) {
  return (
    <div className="metric-card">
      <span className="micro-label">{label}</span>
      <strong className={small ? "metric-value metric-value-small" : "metric-value"}>{value}</strong>
      <span className="metric-detail">{detail}</span>
    </div>
  );
}

function ShieldCheckIcon() {
  return <span className="notice-icon">✓</span>;
}
