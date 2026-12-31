import { useEffect, useMemo, useState } from "react";
import { CheckCircle2, MessageSquareText, Shield, ShieldAlert } from "lucide-react";
import { api } from "../api/client";
import type { AgentResponse, MultiTimeframeAnalysis, RiskProposal, SetupHistoryItem } from "../api/types";
import type { DashboardState } from "../hooks/useDashboard";
import { Badge, EmptyState, ErrorState, formatTime, SectionTitle, directionTone } from "../components/ui";

export default function SetupDetails({
  data,
  selectedSetupId,
  onSelectSetup,
}: {
  data: DashboardState;
  selectedSetupId: string | null;
  onSelectSetup: (id: string) => void;
}) {
  const selected = useMemo(
    () => data.setups.find((item) => item.id === selectedSetupId) ?? data.setups[0] ?? null,
    [data.setups, selectedSetupId],
  );
  const [agent, setAgent] = useState<AgentResponse | null>(null);
  const [agentError, setAgentError] = useState("");
  const [loadingAgent, setLoadingAgent] = useState(false);
  const [confirmError, setConfirmError] = useState("");
  const [confirmMessage, setConfirmMessage] = useState("");
  const [confirming, setConfirming] = useState(false);
  const [acknowledgeConflicts, setAcknowledgeConflicts] = useState(false);
  const [proposal, setProposal] = useState<RiskProposal>({
    entry: 0,
    stop_loss: 0,
    take_profit: 0,
    risk_percent: 0,
  });

  useEffect(() => {
    setAgent(null);
    setAgentError("");
    setConfirmError("");
    setConfirmMessage("");
  }, [selected?.id]);

  if (!selected) {
    return <div className="page-stack"><SectionTitle eyebrow="LIFECYCLE & EVIDENCE" title="Setup details" /><div className="panel"><EmptyState title="No setup history" detail="Scan results and human-reviewed candidates will appear here." /></div></div>;
  }

  const analysis = selected.evidence as unknown as MultiTimeframeAnalysis;
  const lastRisk = [...selected.events].reverse().find((event) => event.risk_assessment)?.risk_assessment ?? null;
  const canConfirm = selected.status === "DETECTED" || selected.status === "WAITING_CONFIRMATION";
  const hasConflicts = Boolean(analysis?.overview?.conflicts?.length);

  async function explain() {
    if (!selected) return;
    setAgentError("");
    setLoadingAgent(true);
    try {
      setAgent(await api.explain(selected.broker_symbol));
    } catch (error) {
      setAgentError(error instanceof Error ? error.message : "AI explanation unavailable.");
    } finally {
      setLoadingAgent(false);
    }
  }

  async function confirm() {
    if (!selected) return;
    setConfirmError("");
    setConfirmMessage("");
    setConfirming(true);
    try {
      const response = await api.confirmSetup(selected.id, proposal, acknowledgeConflicts);
      setConfirmMessage(`Risk result: ${response.risk_assessment.status}. Setup status: ${response.setup.status}. No order was sent.`);
      await data.refresh();
    } catch (error) {
      setConfirmError(error instanceof Error ? error.message : "Setup review failed.");
    } finally {
      setConfirming(false);
    }
  }

  function setProposalValue(key: keyof RiskProposal, value: string) {
    setProposal((current) => ({ ...current, [key]: Number(value) }));
  }

  return (
    <div className="page-stack">
      <SectionTitle eyebrow="HUMAN REVIEW · THEORETICAL SETUP ONLY" title="Setup details" action={<Badge tone={selected.status === "CONFIRMED" ? "positive" : selected.status === "REJECTED" ? "negative" : "warning"}>{selected.status.replaceAll("_", " ")}</Badge>} />
      <div className="setup-detail-layout">
        <aside className="panel setup-list-panel">
          <div className="subsection-heading"><span>SETUP HISTORY</span><span>{data.setups.length}</span></div>
          {data.setups.map((setup) => (
            <button key={setup.id} className={`setup-list-item ${selected.id === setup.id ? "selected" : ""}`} onClick={() => onSelectSetup(setup.id)}>
              <span><strong>{setup.symbol}</strong><span className={setup.direction === "LONG" ? "positive" : "negative"}>{setup.direction}</span></span>
              <span><Badge tone={setup.status === "CONFIRMED" ? "positive" : setup.status === "REJECTED" ? "negative" : "warning"}>{setup.status.replaceAll("_", " ")}</Badge><time>{formatTime(setup.detected_at)}</time></span>
            </button>
          ))}
        </aside>
        <div className="setup-detail-main">
          <section className="panel setup-summary-panel">
            <div className="setup-summary-head">
              <div><div className="eyebrow">{selected.broker_symbol} · {selected.direction}</div><h2>{selected.symbol} <span>setup</span></h2></div>
              <Badge tone={selected.status === "CONFIRMED" ? "positive" : selected.status === "REJECTED" ? "negative" : "warning"}>{selected.status.replaceAll("_", " ")}</Badge>
            </div>
            <p className="reason-copy">{selected.reason}</p>
            <div className="setup-facts">
              <Fact label="Detected" value={formatTime(selected.detected_at)} />
              <Fact label="Last seen" value={formatTime(selected.last_seen_at)} />
              <Fact label="Review expires" value={formatTime(selected.expires_at)} />
              <Fact label="Risk state" value={lastRisk?.status ?? selected.risk_status ?? "NOT REVIEWED"} />
            </div>
            {analysis?.overview && (
              <>
                <div className="detail-section-title">MULTI-TIMEFRAME BIAS</div>
                <div className="bias-summary">
                  <Badge tone={directionTone(analysis.overview.higher_timeframe_direction)}>{analysis.overview.higher_timeframe_direction ?? "UNDETERMINED"}</Badge>
                  <span>{analysis.status.replaceAll("_", " ")}</span>
                  <span>{analysis.overview.evidence.join(" · ") || analysis.overview.reason}</span>
                </div>
                <div className="detail-section-title">TIMEFRAME CONFLUENCES & CONFLICTS</div>
                {analysis.overview.conflicts.length ? analysis.overview.conflicts.map((conflict) => <div className="conflict-line" key={`${conflict.timeframe}-${conflict.as_of}`}><ShieldAlert size={15} /><span><b>{conflict.timeframe}</b> · {conflict.evidence}</span></div>) : <div className="confluence-line"><CheckCircle2 size={15} /><span>No timeframe conflicts were returned in this analysis.</span></div>}
                <EvidenceSummary analysis={analysis} />
              </>
            )}
            {lastRisk && <RiskPanel risk={lastRisk} />}
            <div className="detail-section-title">SETUP LIFECYCLE</div>
            <div className="lifecycle-list">
              {selected.events.map((event, index) => <div className="lifecycle-event" key={`${event.happened_at}-${index}`}><span className="lifecycle-node" /><div><div><Badge tone={event.status === "CONFIRMED" ? "positive" : event.status === "REJECTED" ? "negative" : "warning"}>{event.status.replaceAll("_", " ")}</Badge><time>{formatTime(event.happened_at)}</time></div><p>{event.reason}</p></div></div>)}
            </div>
          </section>
          <div className="detail-side-stack">
            {canConfirm && (
              <section className="panel confirmation-panel">
                <div className="panel-icon-title"><Shield size={17} /><div><div className="eyebrow">YOUR DECISION REQUIRED</div><h3>Review & risk-check</h3></div></div>
                <p className="muted-copy">Enter your proposed levels. The server risk engine validates these inputs and broker specifications. A valid result only records your theoretical confirmation—it never places an order.</p>
                <div className="proposal-fields">
                  <ProposalInput label="Entry price" value={proposal.entry} onChange={(value) => setProposalValue("entry", value)} />
                  <ProposalInput label="Stop loss" value={proposal.stop_loss} onChange={(value) => setProposalValue("stop_loss", value)} />
                  <ProposalInput label="Take profit" value={proposal.take_profit} onChange={(value) => setProposalValue("take_profit", value)} />
                  <ProposalInput label="Your risk (%)" value={proposal.risk_percent} onChange={(value) => setProposalValue("risk_percent", value)} />
                </div>
                {hasConflicts && <label className="acknowledge-label"><input type="checkbox" checked={acknowledgeConflicts} onChange={(event) => setAcknowledgeConflicts(event.target.checked)} /> I have reviewed and acknowledge the timeframe conflicts.</label>}
                {confirmError && <ErrorState message={confirmError} />}
                {confirmMessage && <div className="success-message"><CheckCircle2 size={15} />{confirmMessage}</div>}
                <button className="button button-primary full-width" onClick={() => void confirm()} disabled={confirming || (hasConflicts && !acknowledgeConflicts) || Object.values(proposal).some((value) => !Number.isFinite(value) || value <= 0)}>
                  {confirming ? "Validating…" : "Submit for risk validation"}
                </button>
                <span className="form-disclaimer">Risk limits are server-controlled. Your entry, stop, target and risk request are sent for validation.</span>
              </section>
            )}
            <section className="panel ai-panel">
              <div className="panel-icon-title"><MessageSquareText size={17} /><div><div className="eyebrow">OPTIONAL · GROUNDED EXPLANATION</div><h3>AI analysis</h3></div></div>
              <p className="muted-copy">AI can explain backend-provided evidence in beginner-friendly language. It cannot create levels or override risk checks.</p>
              <button className="button button-secondary full-width" onClick={() => void explain()} disabled={loadingAgent}>{loadingAgent ? "Requesting explanation…" : agent ? "Refresh explanation" : "Explain this setup"}</button>
              {agentError && <ErrorState message={agentError} />}
              {agent && <div className="agent-explanation">
                <Badge tone="accent">{agent.market_bias} · {agent.confidence} confidence</Badge>
                <p>{agent.beginner_friendly_explanation}</p>
                {agent.invalidation_conditions.length > 0 && <div><strong>Invalidation conditions</strong><ul>{agent.invalidation_conditions.map((item) => <li key={item}>{item}</li>)}</ul></div>}
                {agent.missing_confirmations.length > 0 && <div><strong>Missing confirmations</strong><ul>{agent.missing_confirmations.map((item) => <li key={item}>{item}</li>)}</ul></div>}
                {agent.possible_scenarios.length > 0 && <div><strong>Possible scenarios</strong><ul>{agent.possible_scenarios.map((item, index) => <li key={`${item.direction}-${index}`}>{item.direction}: {item.description}</li>)}</ul></div>}
                <small>Confidence describes evidence quality, not probability of success.</small>
              </div>}
            </section>
          </div>
        </div>
      </div>
    </div>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return <div><span>{label}</span><strong>{value}</strong></div>;
}

function ProposalInput({ label, value, onChange }: { label: string; value: number; onChange: (value: string) => void }) {
  return <label className="field-label">{label}<input type="number" min="0" step="any" value={value || ""} onChange={(event) => onChange(event.target.value)} /></label>;
}

function RiskPanel({ risk }: { risk: NonNullable<SetupHistoryItem["events"][number]["risk_assessment"]> }) {
  return (
    <div className="risk-summary">
      <div className="detail-section-title">DETERMINISTIC RISK ASSESSMENT</div>
      <div className="risk-result"><Badge tone={risk.status === "VALID" ? "positive" : risk.status === "INSUFFICIENT_DATA" ? "warning" : "negative"}>{risk.status}</Badge>{risk.risk_reward_ratio !== null && <span>R:R <strong>{risk.risk_reward_ratio.toFixed(2)}</strong></span>}{risk.risk_percent !== null && <span>Risk <strong>{risk.risk_percent}%</strong></span>}{risk.theoretical_monetary_risk !== null && <span>Amount <strong>{risk.theoretical_monetary_risk.toFixed(2)} {risk.monetary_risk_currency}</strong></span>}</div>
      {risk.rejection_reasons.map((reason) => <p className="risk-reason" key={reason}>{reason}</p>)}
      <small>Illustrative risk controls only. No order or broker position is created.</small>
    </div>
  );
}

function EvidenceSummary({ analysis }: { analysis: MultiTimeframeAnalysis }) {
  const breakEvents = [...analysis.overview.latest_bos, ...analysis.overview.latest_choch];
  return (
    <>
      <div className="detail-section-title">CONFIRMED SMC EVIDENCE</div>
      <div className="smc-evidence-grid">
        <EvidenceCount label="BOS / CHoCH" count={breakEvents.length} />
        <EvidenceCount label="Swing levels" count={analysis.overview.relevant_swing_levels.length} />
        <EvidenceCount label="Active order blocks" count={analysis.overview.active_order_blocks.length} />
        <EvidenceCount label="Active FVGs" count={analysis.overview.active_fair_value_gaps.length} />
      </div>
      {breakEvents.slice(0, 5).map((event) => <div className="evidence-summary-row" key={event.id}><Badge tone={directionTone(event.direction)}>{event.direction} {event.type}</Badge><span>{event.evidence}</span><time>{formatTime(event.confirmation_timestamp)}</time></div>)}
      {analysis.overview.active_order_blocks.slice(0, 3).map((zone) => <div className="evidence-summary-row" key={zone.id}><Badge tone={directionTone(zone.direction)}>OB · {zone.timeframe}</Badge><span>{zone.lower_bound} — {zone.upper_bound} · {zone.evidence}</span><time>{formatTime(zone.created_at)}</time></div>)}
      {analysis.overview.active_fair_value_gaps.slice(0, 3).map((zone) => <div className="evidence-summary-row" key={zone.id}><Badge tone={directionTone(zone.direction)}>FVG · {zone.timeframe}</Badge><span>{zone.lower_bound} — {zone.upper_bound} · {zone.evidence}</span><time>{formatTime(zone.created_at)}</time></div>)}
    </>
  );
}

function EvidenceCount({ label, count }: { label: string; count: number }) {
  return <div className="evidence-count"><strong>{count}</strong><span>{label}</span></div>;
}
