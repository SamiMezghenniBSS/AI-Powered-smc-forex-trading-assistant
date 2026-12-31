import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import MarketChart from "./MarketChart";

describe("MarketChart", () => {
  it("does not render candles or patterns when the API returned no candle data", () => {
    render(<MarketChart symbol="EURUSD" timeframe="M15" candles={[]} />);

    expect(screen.getByText("No candle data returned")).toBeInTheDocument();
    expect(
      screen.getByText("The chart stays empty until validated broker candles are available."),
    ).toBeInTheDocument();
    expect(screen.queryByLabelText(/candlestick chart/)).not.toBeInTheDocument();
  });
});
