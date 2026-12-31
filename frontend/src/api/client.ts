import type {
  AgentResponse,
  ManualAnalysisResponse,
  Mt5Health,
  PairHistoricalResponse,
  RiskProposal,
  RiskAssessment,
  ScanResponse,
  ScannerStatus,
  SetupSummary,
  SetupHistoryResponse,
  Timeframe,
  WatchlistEntry,
} from "./types";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      ...init,
      headers: {
        ...(init?.body ? { "Content-Type": "application/json" } : {}),
        ...init?.headers,
      },
    });
  } catch {
    throw new ApiError("Could not reach the backend API.", 0);
  }
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) message = body.detail;
    } catch {
      // Use the HTTP status when an error response is not JSON.
    }
    throw new ApiError(message, response.status);
  }
  return (await response.json()) as T;
}

export const api = {
  mt5Health: () => request<Mt5Health>("/market-data/mt5/health"),
  scannerStatus: () => request<ScannerStatus>("/scanner/status"),
  watchlist: () => request<WatchlistEntry[]>("/scanner/watchlist"),
  updateWatchlist: (entries: WatchlistEntry[]) =>
    request<WatchlistEntry[]>("/scanner/watchlist", {
      method: "PUT",
      body: JSON.stringify({ entries }),
    }),
  latestScan: () => request<ScanResponse>("/scanner/results/latest"),
  setupHistory: () => request<SetupHistoryResponse>("/scanner/setups/history?limit=30"),
  triggerScan: () => request<ScanResponse>("/scanner/scan", { method: "POST" }),
  startScanner: () => request<ScannerStatus>("/scanner/start", { method: "POST" }),
  stopScanner: () => request<ScannerStatus>("/scanner/stop", { method: "POST" }),
  analyze: (
    symbol: string,
    config: {
      higher_timeframe: Timeframe;
      intermediate_timeframe: Timeframe;
      areas_timeframe: Timeframe;
      confirmation_timeframe: Timeframe;
      include_confirmation: boolean;
    },
  ) =>
    request<ManualAnalysisResponse>("/scanner/analyze", {
      method: "POST",
      body: JSON.stringify({
        symbol,
        timeframe_config: config,
      }),
    }),
  historical: (
    symbol: string,
    timeframe: Timeframe,
    start: string,
    end: string,
  ) =>
    request<PairHistoricalResponse>("/analysis/historical-pair", {
      method: "POST",
      body: JSON.stringify({
        symbol,
        start,
        end,
        timeframes: [timeframe],
        limit: 250,
      }),
    }),
  explain: (symbol: string) =>
    request<AgentResponse>("/agent/analyze", {
      method: "POST",
      body: JSON.stringify({ symbol }),
    }),
  confirmSetup: (
    setupId: string,
    proposal: RiskProposal,
    acknowledgeTimeframeConflicts: boolean,
  ) =>
    request<{ setup: SetupSummary; risk_assessment: RiskAssessment }>(
      `/scanner/setups/${encodeURIComponent(setupId)}/confirm`,
      {
        method: "POST",
        body: JSON.stringify({
          proposal,
          acknowledge_timeframe_conflicts: acknowledgeTimeframeConflicts,
          confirm: true,
        }),
      },
    ),
};
