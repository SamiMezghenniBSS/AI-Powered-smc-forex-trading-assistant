import {
  CandlestickSeries,
  ColorType,
  createChart,
  createSeriesMarkers,
  LineStyle,
  type CandlestickData,
  type SeriesMarker,
  type Time,
} from "lightweight-charts";
import { useEffect, useRef } from "react";
import type {
  FairValueGap,
  OrderBlock,
  RiskProposal,
  SmcAnalysis,
  SwingPoint,
  StructureBreak,
  Timeframe,
} from "../api/types";
import { EmptyState } from "./ui";

interface Props {
  symbol: string;
  timeframe: Timeframe;
  candles: { timestamp: string; open: number; high: number; low: number; close: number }[];
  smc?: SmcAnalysis;
  proposal?: RiskProposal | null;
}

type MarkerData = SeriesMarker<Time> & { price: number };

function unixTime(value: string): Time | null {
  const milliseconds = Date.parse(value);
  return Number.isNaN(milliseconds)
    ? null
    : (Math.floor(milliseconds / 1000) as Time);
}

function createMarkers(
  swings: SwingPoint[],
  breaks: StructureBreak[],
): MarkerData[] {
  const markers: MarkerData[] = [];
  for (const swing of swings) {
    const time = unixTime(swing.timestamp);
    if (!time) continue;
    markers.push({
      time,
      price: swing.price,
      position: swing.type === "HIGH" ? "aboveBar" : "belowBar",
      shape: "circle",
      color: swing.type === "HIGH" ? "#e8b86d" : "#6ba9e8",
      text: swing.type === "HIGH" ? "SH" : "SL",
    });
  }
  for (const event of breaks) {
    const time = unixTime(event.confirmation_timestamp);
    if (!time) continue;
    const bullish = event.direction === "BULLISH";
    markers.push({
      time,
      price: event.close,
      position: bullish ? "belowBar" : "aboveBar",
      shape: bullish ? "arrowUp" : "arrowDown",
      color: event.type === "BOS" ? "#62d6a7" : "#e8b86d",
      text: event.type,
    });
  }
  return markers.sort((left, right) => Number(left.time) - Number(right.time));
}

export default function MarketChart({
  symbol,
  timeframe,
  candles,
  smc,
  proposal,
}: Props) {
  const host = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!host.current || candles.length === 0) return;
    const chart = createChart(host.current, {
      width: host.current.clientWidth,
      height: 360,
      layout: {
        background: { type: ColorType.Solid, color: "#11171e" },
        textColor: "#87939f",
        fontFamily: "Inter, ui-sans-serif, system-ui",
      },
      grid: {
        vertLines: { color: "#202830" },
        horzLines: { color: "#202830" },
      },
      rightPriceScale: { borderColor: "#28323c" },
      timeScale: { borderColor: "#28323c", timeVisible: true },
      crosshair: { vertLine: { color: "#53616d" }, horzLine: { color: "#53616d" } },
    });
    const series = chart.addSeries(CandlestickSeries, {
      upColor: "#54c99a",
      downColor: "#ef7777",
      borderUpColor: "#54c99a",
      borderDownColor: "#ef7777",
      wickUpColor: "#54c99a",
      wickDownColor: "#ef7777",
    });
    const chartCandles: CandlestickData<Time>[] = candles.flatMap((candle) => {
      const time = unixTime(candle.timestamp);
      return time
        ? [{ time, open: candle.open, high: candle.high, low: candle.low, close: candle.close }]
        : [];
    });
    series.setData(chartCandles);

    const patternMarkers = createMarkers(
      smc?.swings.swings ?? [],
      smc?.structure_breaks.events ?? [],
    );
    createSeriesMarkers(series, patternMarkers);

    for (const block of smc?.order_blocks.candidates ?? []) {
      if (block.status !== "ACTIVE") continue;
      addZoneLines(series, block, "#6995d3");
    }
    for (const gap of smc?.fair_value_gaps.gaps ?? []) {
      if (gap.status === "INVALIDATED" || gap.status === "FULLY_FILLED") continue;
      addZoneLines(series, gap, "#ae82d8");
    }
    if (proposal) {
      series.createPriceLine({
        price: proposal.entry,
        color: "#62d6a7",
        lineWidth: 1,
        lineStyle: LineStyle.Solid,
        title: "Entry · user proposed",
      });
      series.createPriceLine({
        price: proposal.stop_loss,
        color: "#ef7777",
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        title: "Stop loss",
      });
      series.createPriceLine({
        price: proposal.take_profit,
        color: "#62d6a7",
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        title: "Take profit",
      });
    }
    chart.timeScale().fitContent();

    const resizeObserver = new ResizeObserver((entries) => {
      const width = entries[0]?.contentRect.width;
      if (width) chart.applyOptions({ width });
    });
    resizeObserver.observe(host.current);
    return () => {
      resizeObserver.disconnect();
      chart.remove();
    };
  }, [candles, smc, proposal]);

  return (
    <div className="chart-shell">
      <div className="chart-caption">
        <strong>{symbol}</strong>
        <span>{timeframe}</span>
        <span className="chart-source">Closed broker candles · SMC evidence from API</span>
      </div>
      {candles.length > 0 ? (
        <div className="chart-host" ref={host} aria-label={`${symbol} ${timeframe} candlestick chart`} />
      ) : (
        <EmptyState
          title="No candle data returned"
          detail="The chart stays empty until validated broker candles are available."
        />
      )}
      {candles.length > 0 && (
        <div className="chart-legend">
          <span><i className="legend-swing" /> Swing</span>
          <span><i className="legend-bos" /> BOS</span>
          <span><i className="legend-choch" /> CHoCH</span>
          <span><i className="legend-ob" /> Order block</span>
          <span><i className="legend-fvg" /> FVG</span>
        </div>
      )}
    </div>
  );
}

function addZoneLines(
  series: ReturnType<ReturnType<typeof createChart>["addSeries"]>,
  zone: OrderBlock | FairValueGap,
  color: string,
) {
  for (const [bound, edge] of [
    [zone.lower_bound, "low"],
    [zone.upper_bound, "high"],
  ] as const) {
    series.createPriceLine({
      price: bound,
      color,
      lineWidth: 1,
      lineStyle: LineStyle.Dotted,
      axisLabelVisible: false,
      title: `${"linked_break_id" in zone ? "OB" : "FVG"} ${edge}`,
    });
  }
}
