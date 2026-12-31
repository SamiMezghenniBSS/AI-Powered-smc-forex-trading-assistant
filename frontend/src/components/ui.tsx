import type { ReactNode } from "react";
import { AlertCircle, RefreshCw } from "lucide-react";

export function Badge({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  tone?: "positive" | "negative" | "warning" | "neutral" | "accent";
}) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}

export function SectionTitle({
  eyebrow,
  title,
  action,
}: {
  eyebrow?: string;
  title: string;
  action?: ReactNode;
}) {
  return (
    <div className="section-title">
      <div>
        {eyebrow && <div className="eyebrow">{eyebrow}</div>}
        <h2>{title}</h2>
      </div>
      {action}
    </div>
  );
}

export function LoadingState({ label = "Loading live data…" }: { label?: string }) {
  return (
    <div className="state-card" role="status">
      <span className="spinner" />
      <span>{label}</span>
    </div>
  );
}

export function ErrorState({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="state-card error-state" role="alert">
      <AlertCircle size={18} />
      <span>{message}</span>
      {onRetry && (
        <button className="icon-button" onClick={onRetry} aria-label="Retry">
          <RefreshCw size={15} />
        </button>
      )}
    </div>
  );
}

export function EmptyState({
  title,
  detail,
}: {
  title: string;
  detail?: string;
}) {
  return (
    <div className="empty-state">
      <div className="empty-mark">—</div>
      <strong>{title}</strong>
      {detail && <span>{detail}</span>}
    </div>
  );
}

export function formatTime(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

export function directionTone(
  value: string | null | undefined,
): "positive" | "negative" | "neutral" {
  if (value === "BULLISH" || value === "LONG") return "positive";
  if (value === "BEARISH" || value === "SHORT") return "negative";
  return "neutral";
}
