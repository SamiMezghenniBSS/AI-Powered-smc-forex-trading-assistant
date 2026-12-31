import {
  Activity,
  BarChart3,
  CandlestickChart,
  CircleDot,
  LayoutDashboard,
  Settings2,
  ShieldCheck,
} from "lucide-react";

export type Page =
  | "overview"
  | "scanner"
  | "analysis"
  | "setups"
  | "settings";

const items: { id: Page; label: string; icon: typeof LayoutDashboard }[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "scanner", label: "Market scanner", icon: Activity },
  { id: "analysis", label: "Pair analysis", icon: CandlestickChart },
  { id: "setups", label: "Setup details", icon: CircleDot },
  { id: "settings", label: "Settings", icon: Settings2 },
];

export default function Navigation({
  page,
  onNavigate,
}: {
  page: Page;
  onNavigate: (page: Page) => void;
}) {
  return (
    <aside className="sidebar">
      <a className="brand" href="#" onClick={(event) => event.preventDefault()}>
        <span className="brand-mark"><BarChart3 size={19} /></span>
        <span>SMC Forex<span className="brand-sub">MARKET INTELLIGENCE</span></span>
      </a>
      <div className="nav-label">WORKSPACE</div>
      <nav aria-label="Main navigation">
        {items.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            className={`nav-item ${page === id ? "active" : ""}`}
            aria-current={page === id ? "page" : undefined}
            onClick={() => onNavigate(id)}
          >
            <Icon size={17} strokeWidth={1.8} />
            <span>{label}</span>
            {id === "scanner" && page === id && <span className="nav-active-dot" />}
          </button>
        ))}
      </nav>
      <div className="sidebar-bottom">
        <div className="read-only-note">
          <ShieldCheck size={16} />
          <div><strong>Read-only mode</strong><span>No broker execution</span></div>
        </div>
        <div className="sidebar-version">SMC ENGINE <span>PHASE 8</span></div>
      </div>
    </aside>
  );
}
