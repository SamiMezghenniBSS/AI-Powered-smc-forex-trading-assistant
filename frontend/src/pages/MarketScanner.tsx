import { useMemo, useState } from "react";
import { ArrowDownUp, Play, Search, Square } from "lucide-react";
import type { DashboardState } from "../hooks/useDashboard";
import type { ScanSymbolResult } from "../api/types";
import { Badge, EmptyState, SectionTitle, directionTone, formatTime } from "../components/ui";

export default function MarketScanner({
  data,
  onOpenSetup,
  onScan,
  onStart,
  onStop,
  busy,
}: {
  data: DashboardState;
  onOpenSetup: (id: string) => void;
  onScan: () => void;
  onStart: () => void;
  onStop: () => void;
  busy: boolean;
}) {
  const [symbol, setSymbol] = useState("");
  const [bias, setBias] = useState("ALL");
  const [status, setStatus] = useState("ALL");
  const rows = data.latestScan?.results ?? [];
  const filtered = useMemo(
    () =>
      rows.filter((row) => {
        const direction = row.analysis?.overview.higher_timeframe_direction ?? "NEUTRAL";
        const setupStatus = row.setup?.status ?? "NO_SETUP";
        return (
          row.symbol.toLowerCase().includes(symbol.toLowerCase()) &&
          (bias === "ALL" || direction === bias) &&
          (status === "ALL" || setupStatus === status)
        );
      }),
    [rows, symbol, bias, status],
  );

  return (
    <div className="page-stack">
      <SectionTitle
        eyebrow="LIVE WATCHLIST · CLOSED-CANDLE EVIDENCE"
        title="Market scanner"
        action={<div className="scanner-actions">
          {data.scanner?.running
            ? <button className="button button-secondary" onClick={onStop}><Square size={13} />Stop</button>
            : <button className="button button-secondary" onClick={onStart} disabled={!data.scanner?.enabled}><Play size={13} />Start</button>}
          <button className="button button-primary" onClick={onScan} disabled={busy || !data.scanner?.enabled}>{busy ? "Scanning…" : "Scan now"}</button>
          <div className="scan-meta"><span className="connection-orb online" /> Updated {formatTime(data.latestScan?.completed_at)}</div>
        </div>}
      />
      <div className="panel table-panel">
        <div className="table-toolbar">
          <div className="table-count"><strong>{filtered.length.toString().padStart(2, "0")}</strong> pairs <span>·</span> {data.latestScan?.status ?? "NO SCAN"}</div>
          <div className="filter-row">
            <label className="search-field"><Search size={15} /><input aria-label="Filter symbol" placeholder="Search pair…" value={symbol} onChange={(event) => setSymbol(event.target.value)} /></label>
            <select aria-label="Filter bias" value={bias} onChange={(event) => setBias(event.target.value)}>
              <option value="ALL">All bias</option><option value="BULLISH">Bullish</option><option value="BEARISH">Bearish</option><option value="NEUTRAL">Neutral / unknown</option>
            </select>
            <select aria-label="Filter status" value={status} onChange={(event) => setStatus(event.target.value)}>
              <option value="ALL">All statuses</option><option value="NO_SETUP">No setup</option><option value="DETECTED">Detected</option><option value="WAITING_CONFIRMATION">Waiting review</option><option value="CONFIRMED">Confirmed</option><option value="INVALIDATED">Invalidated</option><option value="EXPIRED">Expired</option><option value="REJECTED">Rejected</option>
            </select>
          </div>
        </div>
        {filtered.length > 0 ? (
          <div className="table-scroll">
            <table>
              <thead><tr><th>SYMBOL <ArrowDownUp size={11} /></th><th>H4 BIAS</th><th>H1 STRUCTURE</th><th>M15 SETUP</th><th>M5 CONFIRMATION</th><th>LATEST PATTERN</th><th>SETUP STATUS</th><th>LAST SCAN</th></tr></thead>
              <tbody>
                {filtered.map((row) => <ScannerRow key={row.symbol} row={row} onOpenSetup={onOpenSetup} scannedAt={data.latestScan?.completed_at ?? null} />)}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState title={rows.length ? "No pairs match these filters" : "No scan results"} detail={rows.length ? "Adjust the symbol, bias, or setup filters." : "Trigger a scan to populate the market table."} />
        )}
      </div>
      <div className="scanner-footnote"><span className="footnote-marker">i</span> Candidates require aligned H4/H1 structure and a same-direction, confirmed M15 BOS. This is not a trade signal.</div>
    </div>
  );
}

function ScannerRow({
  row,
  onOpenSetup,
  scannedAt,
}: {
  row: ScanSymbolResult;
  onOpenSetup: (id: string) => void;
  scannedAt: string | null;
}) {
  const analysis = row.analysis;
  const h1 = analysis?.timeframes.find((item) => item.role === "INTERMEDIATE");
  const m15 = analysis?.timeframes.find((item) => item.role === "AREAS");
  const m5 = analysis?.timeframes.find((item) => item.role === "CONFIRMATION");
  const latestPattern = analysis ? findLatestPattern(analysis) : null;
  const m15Event = latestBreak(m15?.smc?.structure_breaks.events ?? [], "BOS");
  const m5Event = latestBreak(m5?.smc?.structure_breaks.events ?? []);
  return (
    <tr>
      <td><strong className="table-symbol">{row.symbol}</strong><small>{row.broker_symbol}</small></td>
      <td><Badge tone={directionTone(analysis?.overview.higher_timeframe_direction)}>{analysis?.overview.higher_timeframe_direction ?? "UNAVAILABLE"}</Badge></td>
      <td><span className={`structure-text ${directionTone(h1?.direction)}`}>{h1?.direction ?? "—"}</span></td>
      <td>{m15Event ? <span className={`pattern-tag ${directionTone(m15Event.direction)}`}>{m15Event.direction} {m15Event.type}</span> : <span className="muted-small">{m15?.analysis_status === "INSUFFICIENT_DATA" ? "Insufficient data" : "No confirmed BOS"}</span>}</td>
      <td>{m5Event ? <span className={`pattern-tag ${directionTone(m5Event.direction)}`}>{m5Event.direction} {m5Event.type}</span> : <span className="muted-small">{m5?.required === false ? "Optional" : "No confirmation"}</span>}</td>
      <td>{latestPattern ? <span className="pattern-tag">{latestPattern.label}</span> : <span className="muted-small">{row.error ? "Analysis error" : "—"}</span>}</td>
      <td>{row.setup ? (
        <button className="table-status-button" onClick={() => onOpenSetup(row.setup!.id)}>
          <Badge tone={row.setup.status === "CONFIRMED" ? "positive" : row.setup.status === "REJECTED" ? "negative" : "warning"}>{row.setup.status.replaceAll("_", " ")}</Badge>
        </button>
      ) : <Badge tone="neutral">{row.error ? "ERROR" : "—"}</Badge>}</td>
      <td className="table-time">{formatTime(scannedAt)}</td>
    </tr>
  );
}

function latestBreak(
  events: NonNullable<ScanSymbolResult["analysis"]>["overview"]["latest_bos"],
  type?: "BOS",
) {
  return events
    .filter((event) => type === undefined || event.type === type)
    .sort((left, right) => right.confirmation_timestamp.localeCompare(left.confirmation_timestamp))[0];
}

function findLatestPattern(analysis: NonNullable<ScanSymbolResult["analysis"]>): { label: string; timestamp: string } | null {
  const patterns = analysis.timeframes.flatMap((layer) => {
    if (!layer.smc) return [];
    return [
      ...layer.smc.structure_breaks.events.map((event) => ({
        label: `${event.type} · ${event.direction} · ${layer.timeframe}`,
        timestamp: event.confirmation_timestamp,
      })),
      ...layer.smc.order_blocks.candidates.map((block) => ({
        label: `ORDER BLOCK · ${block.direction} · ${layer.timeframe}`,
        timestamp: block.created_at,
      })),
      ...layer.smc.fair_value_gaps.gaps.map((gap) => ({
        label: `FVG · ${gap.direction} · ${layer.timeframe}`,
        timestamp: gap.created_at,
      })),
    ];
  });
  return patterns.sort((left, right) => right.timestamp.localeCompare(left.timestamp))[0] ?? null;
}
