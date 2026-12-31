import { useEffect, useState } from "react";
import { Check, EyeOff, Plus, Save, Trash2 } from "lucide-react";
import { api } from "../api/client";
import type { Timeframe, WatchlistEntry } from "../api/types";
import type { DashboardState } from "../hooks/useDashboard";
import { ErrorState, SectionTitle } from "../components/ui";

const timeframeKey = "smc-dashboard-timeframe-preferences";
const timeframes: Timeframe[] = ["H4", "H1", "M15", "M5", "M30", "D1"];

interface Preferences {
  higher_timeframe: Timeframe;
  intermediate_timeframe: Timeframe;
  areas_timeframe: Timeframe;
  confirmation_timeframe: Timeframe;
  include_confirmation: boolean;
}

const defaults: Preferences = {
  higher_timeframe: "H4",
  intermediate_timeframe: "H1",
  areas_timeframe: "M15",
  confirmation_timeframe: "M5",
  include_confirmation: true,
};

export default function Settings({
  data,
}: {
  data: DashboardState;
}) {
  const [entries, setEntries] = useState<WatchlistEntry[]>(data.watchlist);
  const [newSymbol, setNewSymbol] = useState("");
  const [preferences, setPreferences] = useState<Preferences>(() => readPreferences());
  const [error, setError] = useState("");
  const [saved, setSaved] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => setEntries(data.watchlist), [data.watchlist]);

  async function saveWatchlist() {
    setError("");
    setSaved("");
    setSaving(true);
    try {
      const updated = await api.updateWatchlist(entries);
      data.setWatchlist(updated);
      setEntries(updated);
      setSaved("Watchlist saved to the backend.");
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Could not save watchlist.");
    } finally {
      setSaving(false);
    }
  }

  function updatePreferences(next: Preferences) {
    setPreferences(next);
    localStorage.setItem(timeframeKey, JSON.stringify(next));
    setSaved("Analysis timeframes saved in this browser. They apply to manual pair analysis only.");
  }

  function addSymbol() {
    const normalized = newSymbol.trim().toUpperCase();
    if (!/^[A-Z]{6}$/.test(normalized) || entries.some((entry) => entry.symbol === normalized)) {
      setError("Enter a unique six-letter Forex pair, such as EURUSD.");
      return;
    }
    setError("");
    setEntries((current) => [...current, { symbol: normalized, broker_symbol: normalized, enabled: true }]);
    setNewSymbol("");
  }

  return (
    <div className="page-stack">
      <SectionTitle eyebrow="PREFERENCES & BACKEND CONFIGURATION" title="Settings" action={<span className="read-only-chip">NO SECRETS IN BROWSER</span>} />
      {error && <ErrorState message={error} />}
      {saved && <div className="success-message"><Check size={15} />{saved}</div>}
      <div className="settings-grid">
        <section className="panel settings-main-panel">
          <div className="settings-section-head"><div><div className="eyebrow">SYMBOL UNIVERSE</div><h2>Watchlist</h2></div><button className="button button-secondary" onClick={() => void saveWatchlist()} disabled={saving}><Save size={15} />{saving ? "Saving…" : "Save watchlist"}</button></div>
          <p className="muted-copy">These pairs are persisted by the scanner API. Broker-specific symbols must preserve the six-letter pair and may use a suffix.</p>
          <div className="watchlist-edit-list">
            {entries.map((entry, index) => (
              <div className="watchlist-edit-row" key={`${entry.symbol}-${index}`}>
                <label className="toggle-control"><input type="checkbox" checked={entry.enabled} onChange={(event) => setEntries((current) => current.map((item, position) => position === index ? { ...item, enabled: event.target.checked } : item))} /><span className="toggle-track" /><span className="sr-only">Enable {entry.symbol}</span></label>
                <strong>{entry.symbol}</strong>
                <span className="mapping-arrow">→</span>
                <input aria-label={`Broker symbol for ${entry.symbol}`} value={entry.broker_symbol} onChange={(event) => setEntries((current) => current.map((item, position) => position === index ? { ...item, broker_symbol: event.target.value.toUpperCase() } : item))} />
                <button className="icon-button danger-hover" aria-label={`Remove ${entry.symbol}`} disabled={entries.length <= 1} onClick={() => setEntries((current) => current.filter((_, position) => position !== index))}><Trash2 size={15} /></button>
              </div>
            ))}
          </div>
          <div className="add-symbol-row"><input aria-label="New Forex symbol" placeholder="Add pair · EURUSD" value={newSymbol} onChange={(event) => setNewSymbol(event.target.value)} onKeyDown={(event) => event.key === "Enter" && addSymbol()} /><button className="button button-secondary" onClick={addSymbol}><Plus size={15} />Add pair</button></div>
        </section>

        <section className="panel">
          <div className="eyebrow">MANUAL ANALYSIS DEFAULTS</div><h2 className="settings-title">Timeframe roles</h2>
          <p className="muted-copy">Saved locally in this browser and sent as overrides for manual pair analysis. Scanner timeframe rules remain server-configured.</p>
          <div className="preferences-fields">
            <PreferenceSelect label="Higher timeframe" value={preferences.higher_timeframe} field="higher_timeframe" prefs={preferences} onChange={updatePreferences} />
            <PreferenceSelect label="Intermediate timeframe" value={preferences.intermediate_timeframe} field="intermediate_timeframe" prefs={preferences} onChange={updatePreferences} />
            <PreferenceSelect label="Areas / setup timeframe" value={preferences.areas_timeframe} field="areas_timeframe" prefs={preferences} onChange={updatePreferences} />
            <PreferenceSelect label="Confirmation timeframe" value={preferences.confirmation_timeframe} field="confirmation_timeframe" prefs={preferences} onChange={updatePreferences} />
          </div>
          <label className="checkbox-label"><input type="checkbox" checked={preferences.include_confirmation} onChange={(event) => updatePreferences({ ...preferences, include_confirmation: event.target.checked })} /> Include confirmation timeframe</label>
        </section>

        <section className="panel settings-info-card">
          <div className="eyebrow">SERVER-OWNED</div><h2 className="settings-title">Scanner & risk</h2>
          <div className="read-only-setting"><span>Scheduled scanner</span><strong>{data.scanner?.enabled ? "Enabled" : "Unavailable"}</strong></div>
          <div className="read-only-setting"><span>Scan interval</span><strong>{data.scanner ? `${data.scanner.interval_minutes} minutes` : "Not available"}</strong></div>
          <div className="read-only-setting"><span>Risk guardrails</span><strong>Configured on backend</strong></div>
          <div className="settings-callout"><EyeOff size={16} /><span>Risk limits are enforced by the server. This backend exposes no settings-write API for changing scan interval or risk thresholds from the dashboard.</span></div>
          <p className="settings-help">Configure scanner defaults in <code>config/watchlist.yaml</code> and risk limits in <code>config/trading.yaml</code>, then restart the backend.</p>
        </section>

        <section className="panel settings-info-card">
          <div className="eyebrow">LLM PROVIDER</div><h2 className="settings-title">AI explanations</h2>
          <div className="read-only-setting"><span>Provider credentials</span><strong>Backend only</strong></div>
          <div className="settings-callout"><EyeOff size={16} /><span>The dashboard never requests, stores, or displays API keys or passwords. Provider/model settings are not exposed by the current API.</span></div>
          <p className="settings-help">Set provider and model in the backend environment. Keep credentials in the backend secret environment; the AI remains optional.</p>
        </section>
      </div>
    </div>
  );
}

function PreferenceSelect({
  label,
  value,
  field,
  prefs,
  onChange,
}: {
  label: string;
  value: Timeframe;
  field: keyof Preferences;
  prefs: Preferences;
  onChange: (value: Preferences) => void;
}) {
  const used = [prefs.higher_timeframe, prefs.intermediate_timeframe, prefs.areas_timeframe, prefs.confirmation_timeframe];
  return <label className="field-label">{label}<select value={value} onChange={(event) => {
    const next = { ...prefs, [field]: event.target.value as Timeframe };
    if (new Set([next.higher_timeframe, next.intermediate_timeframe, next.areas_timeframe, next.confirmation_timeframe]).size === 4) onChange(next);
  }}>{timeframes.map((tf) => <option key={tf} value={tf} disabled={tf !== value && used.includes(tf)}>{tf}</option>)}</select></label>;
}

function readPreferences(): Preferences {
  try {
    return { ...defaults, ...JSON.parse(localStorage.getItem(timeframeKey) ?? "{}") };
  } catch {
    return defaults;
  }
}
