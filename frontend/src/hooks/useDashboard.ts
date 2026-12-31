import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import type {
  Mt5Health,
  ScanResponse,
  ScannerStatus,
  SetupHistoryItem,
  WatchlistEntry,
} from "../api/types";

export interface DashboardState {
  mt5: Mt5Health | null;
  scanner: ScannerStatus | null;
  watchlist: WatchlistEntry[];
  latestScan: ScanResponse | null;
  setups: SetupHistoryItem[];
  errors: string[];
  loading: boolean;
  refresh: () => Promise<void>;
  setWatchlist: (entries: WatchlistEntry[]) => void;
}

export function useDashboard(): DashboardState {
  const [mt5, setMt5] = useState<Mt5Health | null>(null);
  const [scanner, setScanner] = useState<ScannerStatus | null>(null);
  const [watchlist, setWatchlist] = useState<WatchlistEntry[]>([]);
  const [latestScan, setLatestScan] = useState<ScanResponse | null>(null);
  const [setups, setSetups] = useState<SetupHistoryItem[]>([]);
  const [errors, setErrors] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    const results = await Promise.allSettled([
      api.mt5Health(),
      api.scannerStatus(),
      api.watchlist(),
      api.latestScan(),
      api.setupHistory(),
    ] as const);
    const messages: string[] = [];
    if (results[0].status === "fulfilled") setMt5(results[0].value);
    else messages.push(`MT5 status: ${message(results[0].reason)}`);
    if (results[1].status === "fulfilled") setScanner(results[1].value);
    else messages.push(`Scanner status: ${message(results[1].reason)}`);
    if (results[2].status === "fulfilled") setWatchlist(results[2].value);
    else messages.push(`Watchlist: ${message(results[2].reason)}`);
    if (results[3].status === "fulfilled") setLatestScan(results[3].value);
    else if (!(results[3].reason instanceof Error && "status" in results[3].reason && results[3].reason.status === 404)) {
      messages.push(`Latest scan: ${message(results[3].reason)}`);
    }
    if (results[4].status === "fulfilled") setSetups(results[4].value.setups);
    else messages.push(`Setup history: ${message(results[4].reason)}`);
    setErrors(messages);
    setLoading(false);
  }, []);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), 30_000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  return {
    mt5,
    scanner,
    watchlist,
    latestScan,
    setups,
    errors,
    loading,
    refresh,
    setWatchlist,
  };
}

function message(error: unknown): string {
  return error instanceof Error ? error.message : "Unexpected request error";
}
