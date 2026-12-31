import { useState } from "react";
import { Link2 } from "lucide-react";
import { api } from "./api/client";
import Navigation, { type Page } from "./components/Navigation";
import { ErrorState } from "./components/ui";
import MarketScanner from "./pages/MarketScanner";
import Overview from "./pages/Overview";
import PairAnalysis from "./pages/PairAnalysis";
import Settings from "./pages/Settings";
import SetupDetails from "./pages/SetupDetails";
import { useDashboard } from "./hooks/useDashboard";

const titles: Record<Page, string> = {
  overview: "Overview",
  scanner: "Market scanner",
  analysis: "Pair analysis",
  setups: "Setup details",
  settings: "Settings",
};

export default function App() {
  const data = useDashboard();
  const [page, setPage] = useState<Page>("overview");
  const [selectedSetupId, setSelectedSetupId] = useState<string | null>(null);
  const [scanBusy, setScanBusy] = useState(false);
  const [actionError, setActionError] = useState("");

  async function runScan() {
    setActionError("");
    setScanBusy(true);
    try {
      await api.triggerScan();
      await data.refresh();
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "Could not run scanner.");
    } finally {
      setScanBusy(false);
    }
  }

  async function setScannerState(action: "start" | "stop") {
    setActionError("");
    try {
      if (action === "start") await api.startScanner();
      else await api.stopScanner();
      await data.refresh();
    } catch (error) {
      setActionError(error instanceof Error ? error.message : `Could not ${action} scanner.`);
    }
  }

  function openSetup(id: string) {
    setSelectedSetupId(id);
    setPage("setups");
  }

  return (
    <div className="app-shell">
      <Navigation page={page} onNavigate={setPage} />
      <div className="app-main">
        <header className="topbar">
          <div className="breadcrumb"><span>Workspace</span><span>/</span><strong>{titles[page]}</strong></div>
          <div className="topbar-actions">
            <Link2 size={15} />
            <span>MT5</span>
            <span className={`connection-orb ${data.mt5?.connected ? "online" : "offline"}`} />
            <strong className="topbar-connection">{data.mt5?.connected ? "Connected" : "Disconnected"}</strong>
          </div>
        </header>
        <main className="main-content">
          {actionError && <ErrorState message={actionError} />}
          {page === "overview" && <Overview data={data} onNavigate={setPage} onOpenSetup={openSetup} onScan={() => void runScan()} scanning={scanBusy} />}
          {page === "scanner" && <MarketScanner data={data} onOpenSetup={openSetup} onScan={() => void runScan()} onStart={() => void setScannerState("start")} onStop={() => void setScannerState("stop")} busy={scanBusy} />}
          {page === "analysis" && <PairAnalysis data={data} />}
          {page === "setups" && <SetupDetails data={data} selectedSetupId={selectedSetupId} onSelectSetup={setSelectedSetupId} />}
          {page === "settings" && <Settings data={data} />}
        </main>
        <footer className="app-footer"><span>SMC Forex Agent · Market Intelligence</span><span>Analysis only <i /> Never executes trades</span></footer>
      </div>
    </div>
  );
}
