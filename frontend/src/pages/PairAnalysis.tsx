import { useMemo, useState } from "react";
import { ArrowRight, Play, RotateCw } from "lucide-react";
import { api } from "../api/client";
import type {
  ManualAnalysisResponse,
  MultiTimeframeAnalysis,
  PairHistoricalResponse,
  Timeframe,
} from "../api/types";
import MarketChart from "../components/MarketChart";
import type { DashboardState } from "../hooks/useDashboard";
import { Badge, EmptyState, ErrorState, formatTime, SectionTitle, directionTone } from "../components/ui";

const availableTimeframes: Timeframe[] = ["H4", "H1", "M15", "M5", "M30", "D1"];
const preferenceKey = "smc-dashboard-timeframe-preferences";

interface AnalysisConfig {
  higher_timeframe: Timeframe;
  intermediate_timeframe: Timeframe;
  areas_timeframe: Timeframe;
  confirmation_timeframe: Timeframe;
  include_confirmation: boolean;
}

const initialConfig: AnalysisConfig = {
  higher_timeframe: "H4",
  intermediate_timeframe: "H1",
  areas_timeframe: "M15",
  confirmation_timeframe: "M5",
  include_confirmation: true,
};

export default function PairAnalysis({
  data,
}: {
  data: DashboardState;
}) {
  const symbols = useMemo(
    () => data.watchlist.filter((entry) => entry.enabled),
    [data.watchlist],
  );
  const [symbol, setSymbol] = useState(symbols[0]?.symbol ?? "EURUSD");
  const [config, setConfig] = useState<AnalysisConfig>(() => {
    try {
      return { ...initialConfig, ...JSON.parse(localStorage.getItem(preferenceKey) ?? "{}") };
    } catch {
      return initialConfig;
    }
  });
  const [chartTimeframe, setChartTimeframe] = useState<Timeframe>("M15");
  const [result, setResult] = useState<ManualAnalysisResponse | null>(null);
  const [chartData, setChartData] = useState<PairHistoricalResponse | null>(null);
  const [error, setError] = useState("");
  const [chartError, setChartError] = useState("");
  const [busy, setBusy] = useState(false);

  async function runAnalysis() {
    setError("");
    setChartError("");
    setBusy(true);
    try {
      const response = await api.analyze(symbol, config);
      setResult(response);
      const now = Date.now();
      const days = chartTimeframe === "H4" ? 180 : chartTimeframe === "H1" ? 60 : chartTimeframe === "M30" ? 30 : chartTimeframe === "M15" ? 20 : chartTimeframe === "M5" ? 10 : 365;
      try {
        const history = await api.historical(
          response.analysis.symbol,
          chartTimeframe,
          new Date(now - days * 24 * 60 * 60 * 1000).toISOString(),
          new Date(now).toISOString(),
        );
        setChartData(history);
      } catch (chartFailure) {
        setChartData(null);
        setChartError(chartFailure instanceof Error ? chartFailure.message : "Historical chart request failed.");
      }
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Analysis request failed.");
      setResult(null);
      setChartData(null);
    } finally {
      setBusy(false);
    }
  }

  function changeConfig(key: keyof AnalysisConfig, value: string | boolean) {
    const next = { ...config, [key]: value };
    const roleValues = [next.higher_timeframe, next.intermediate_timeframe, next.areas_timeframe, next.confirmation_timeframe];
    if (new Set(roleValues).size !== roleValues.length) return;
    setConfig(next);
    localStorage.setItem(preferenceKey, JSON.stringify(next));
  }

  const chartSeries = chartData?.timeframes[0];
  const chartSmc = chartData?.smc_analysis[0];
  const chartCandles = chartSeries?.candles ?? [];

  return (
    <div className="page-stack">
      <SectionTitle eyebrow="MANUAL REVIEW · SAME DETERMINISTIC PIPELINE" title="Pair analysis" action={<span className="read-only-chip">CLOSED CANDLES ONLY</span>} />
      <section className="panel analysis-controls">
        <div className="analysis-control-row">
          <label className="field-label">Forex pair
            <select value={symbol} onChange={(event) => setSymbol(event.target.value)}>
              {symbols.length === 0 && <option value="EURUSD">EURUSD</option>}
              {symbols.map((entry) => <option key={entry.symbol} value={entry.symbol}>{entry.symbol} · {entry.broker_symbol}</option>)}
            </select>
          </label>
          <RoleSelect label="Higher timeframe" value={config.higher_timeframe} field="higher_timeframe" config={config} onChange={changeConfig} />
          <RoleSelect label="Intermediate" value={config.intermediate_timeframe} field="intermediate_timeframe" config={config} onChange={changeConfig} />
          <RoleSelect label="Areas / setup" value={config.areas_timeframe} field="areas_timeframe" config={config} onChange={changeConfig} />
          <RoleSelect label="Confirmation" value={config.confirmation_timeframe} field="confirmation_timeframe" config={config} onChange={changeConfig} />
          <button className="button button-primary analyze-button" onClick={() => void runAnalysis()} disabled={busy || !symbol}>
            {busy ? <RotateCw size={15} className="spin" /> : <Play size={14} fill="currentColor" />}
            {busy ? "Analyzing…" : "Analyze pair"}
          </button>
        </div>
        <label className="checkbox-label"><input type="checkbox" checked={config.include_confirmation} onChange={(event) => changeConfig("include_confirmation", event.target.checked)} /> Include lower-timeframe confirmation in analysis</label>
      </section>
      {error && <ErrorState message={error} />}
      {result ? (
        <div className="analysis-layout">
          <section className="panel">
            <div className="analysis-overview-head">
              <div><div className="eyebrow">MULTI-TIMEFRAME STRUCTURE</div><h2>{result.analysis.symbol}</h2></div>
              <Badge tone={directionTone(result.analysis.overview.higher_timeframe_direction)}>{result.analysis.status.replaceAll("_", " ")}</Badge>
            </div>
            <p className="muted-copy">{result.analysis.overview.reason ?? "Observed structure and patterns are shown by their source timeframe."}</p>
            <div className="timeframe-cards">
              {result.analysis.timeframes.map((layer) => (
                <div className="timeframe-card" key={layer.timeframe}>
                  <div className="timeframe-card-top"><span>{layer.timeframe}</span><Badge tone={directionTone(layer.direction)}>{layer.direction ?? layer.analysis_status}</Badge></div>
                  <div className="timeframe-role">{layer.role.toLowerCase()}</div>
                  <div className="timeframe-candles">{layer.candle_count} closed candles</div>
                  <div className="timeframe-date">{formatTime(layer.latest_closed_timestamp)}</div>
                </div>
              ))}
            </div>
            {result.analysis.overview.conflicts.length > 0 && (
              <div className="conflict-box"><strong>Timeframe conflicts</strong>{result.analysis.overview.conflicts.map((conflict) => <p key={`${conflict.timeframe}-${conflict.as_of}`}>{conflict.timeframe}: {conflict.evidence}</p>)}</div>
            )}
            <PatternEvidence analysis={result.analysis} />
          </section>
          <section className="panel chart-panel">
            <div className="chart-toolbar">
              <div><div className="eyebrow">PRICE ACTION · SOURCE DATA</div><h2>Interactive chart</h2></div>
              <select aria-label="Chart timeframe" value={chartTimeframe} onChange={(event) => setChartTimeframe(event.target.value as Timeframe)}>{availableTimeframes.map((tf) => <option key={tf}>{tf}</option>)}</select>
            </div>
            {chartError && <ErrorState message={chartError} />}
            <MarketChart
              symbol={chartData?.symbol ?? result.analysis.symbol}
              timeframe={chartTimeframe}
              candles={chartCandles}
              smc={chartSmc}
              proposal={result.setup?.proposal}
            />
          </section>
        </div>
      ) : (
        !error && <div className="panel pair-empty"><EmptyState title="Select a pair and run analysis" detail="The chart and SMC overlays will only appear when returned by the backend." /><button className="text-button" onClick={() => void runAnalysis()}>Start analysis <ArrowRight size={14} /></button></div>
      )}
    </div>
  );
}

function RoleSelect({
  label,
  value,
  field,
  config,
  onChange,
}: {
  label: string;
  value: Timeframe;
  field: keyof AnalysisConfig;
  config: AnalysisConfig;
  onChange: (key: keyof AnalysisConfig, value: string | boolean) => void;
}) {
  const currentValues = [
    config.higher_timeframe,
    config.intermediate_timeframe,
    config.areas_timeframe,
    config.confirmation_timeframe,
  ];
  return (
    <label className="field-label">{label}
      <select value={value} onChange={(event) => onChange(field, event.target.value)}>
        {availableTimeframes.map((timeframe) => <option key={timeframe} value={timeframe} disabled={timeframe !== value && currentValues.includes(timeframe)}>{timeframe}</option>)}
      </select>
    </label>
  );
}

function PatternEvidence({ analysis }: { analysis: MultiTimeframeAnalysis }) {
  const patterns = analysis.timeframes.flatMap((layer) =>
    layer.smc
      ? [
          ...layer.smc.structure_breaks.events.map((event) => ({ id: event.id, timeframe: layer.timeframe, title: `${event.direction} ${event.type}`, time: event.confirmation_timestamp, detail: event.evidence, tone: event.direction })),
          ...layer.smc.order_blocks.candidates.filter((item) => item.status === "ACTIVE").map((item) => ({ id: item.id, timeframe: layer.timeframe, title: `${item.direction} order-block candidate`, time: item.created_at, detail: item.evidence, tone: item.direction })),
          ...layer.smc.fair_value_gaps.gaps.filter((item) => item.status === "ACTIVE" || item.status === "PARTIALLY_FILLED").map((item) => ({ id: item.id, timeframe: layer.timeframe, title: `${item.direction} fair value gap`, time: item.created_at, detail: item.evidence, tone: item.direction })),
        ]
      : [],
  );
  return (
    <div className="evidence-section">
      <div className="subsection-heading"><span>DETECTED SMC EVIDENCE</span><span>{patterns.length} items</span></div>
      {patterns.length ? patterns.slice(0, 12).map((item) => (
        <div className="evidence-row" key={`${item.timeframe}-${item.id}`}>
          <span className="evidence-tf">{item.timeframe}</span>
          <Badge tone={directionTone(item.tone)}>{item.title}</Badge>
          <span className="evidence-detail">{item.detail}</span>
          <time>{formatTime(item.time)}</time>
        </div>
      )) : <EmptyState title="No confirmed patterns" detail="Insufficient or neutral evidence is not promoted into a pattern." />}
    </div>
  );
}
