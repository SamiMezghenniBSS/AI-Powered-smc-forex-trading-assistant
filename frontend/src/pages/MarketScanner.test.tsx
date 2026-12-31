import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import MarketScanner from "./MarketScanner";
import type { DashboardState } from "../hooks/useDashboard";
import type {
  MultiTimeframeAnalysis,
  ScanResponse,
  SmcAnalysis,
  Timeframe,
  TimeframeAnalysis,
} from "../api/types";

function smc(timeframe: Timeframe): SmcAnalysis {
  return {
    status: "NONE",
    timeframe,
    swings: { swings: [] },
    structure_breaks: { events: [] },
    order_blocks: { candidates: [] },
    fair_value_gaps: { gaps: [] },
  };
}

function layer(
  timeframe: Timeframe,
  role: TimeframeAnalysis["role"],
  direction: TimeframeAnalysis["direction"],
  required = true,
): TimeframeAnalysis {
  return {
    timeframe,
    role,
    required,
    data_status: "AVAILABLE",
    analysis_status: "CONFIRMED",
    source: "fixture",
    candle_count: 100,
    latest_closed_timestamp: "2026-12-30T12:00:00Z",
    latest_closed_candle: null,
    direction,
    smc: smc(timeframe),
    reason: null,
  };
}

function analysis(symbol: string, direction: "BULLISH" | "BEARISH", layers: TimeframeAnalysis[]): MultiTimeframeAnalysis {
  return {
    symbol,
    as_of: "2026-12-30T12:00:00Z",
    status: direction === "BULLISH" ? "BULLISH_ALIGNMENT" : "BEARISH_ALIGNMENT",
    timeframes: layers,
    overview: {
      symbol,
      as_of: "2026-12-30T12:00:00Z",
      status: direction === "BULLISH" ? "BULLISH_ALIGNMENT" : "BEARISH_ALIGNMENT",
      higher_timeframe: "H4",
      higher_timeframe_direction: direction,
      latest_bos: [],
      latest_choch: [],
      relevant_swing_levels: [],
      active_order_blocks: [],
      active_fair_value_gaps: [],
      potential_support: [],
      potential_resistance: [],
      conflicts: [],
      evidence: [],
      reason: null,
    },
  };
}

const scan: ScanResponse = {
  id: "scan-1",
  status: "COMPLETE",
  scanned_at: "2026-12-30T12:00:00Z",
  completed_at: "2026-12-30T12:01:00Z",
  setups_detected: 1,
  results: [
    {
      symbol: "EURUSD",
      broker_symbol: "EURUSD.pro",
      error: null,
      setup: null,
      analysis: analysis("EURUSD.pro", "BULLISH", [
        layer("H1", "INTERMEDIATE", "BULLISH"),
        layer("M15", "AREAS", null),
        layer("M5", "CONFIRMATION", null, false),
      ]),
    },
    {
      symbol: "USDJPY",
      broker_symbol: "USDJPY",
      error: null,
      setup: null,
      analysis: analysis("USDJPY", "BEARISH", [
        layer("H1", "INTERMEDIATE", "BEARISH"),
      ]),
    },
  ],
};

function dashboard(): DashboardState {
  return {
    mt5: null,
    scanner: null,
    watchlist: [],
    latestScan: scan,
    setups: [],
    errors: [],
    loading: false,
    refresh: vi.fn(async () => {}),
    setWatchlist: vi.fn(),
  };
}

describe("MarketScanner", () => {
  it("filters the displayed pairs by symbol and directional bias", () => {
    render(
      <MarketScanner
        data={dashboard()}
        onOpenSetup={vi.fn()}
        onScan={vi.fn()}
        onStart={vi.fn()}
        onStop={vi.fn()}
        busy={false}
      />,
    );

    fireEvent.change(screen.getByLabelText("Filter bias"), {
      target: { value: "BEARISH" },
    });
    expect(screen.getByRole("row", { name: /USDJPY/ })).toBeInTheDocument();
    expect(screen.queryByRole("row", { name: /EURUSD/ })).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Filter symbol"), {
      target: { value: "EUR" },
    });
    expect(screen.getByText("No pairs match these filters")).toBeInTheDocument();
  });

  it("shows clear empty results when no scan exists", () => {
    render(
      <MarketScanner
        data={{ ...dashboard(), latestScan: null }}
        onOpenSetup={vi.fn()}
        onScan={vi.fn()}
        onStart={vi.fn()}
        onStop={vi.fn()}
        busy={false}
      />,
    );
    expect(screen.getByText("No scan results")).toBeInTheDocument();
    expect(screen.getByText(/Trigger a scan/)).toBeInTheDocument();
  });
});
