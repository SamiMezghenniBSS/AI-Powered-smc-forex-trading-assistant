export type Timeframe = "M5" | "M15" | "M30" | "H1" | "H4" | "D1";
export type Direction = "BULLISH" | "BEARISH" | "NEUTRAL";

export interface Mt5Health {
  connected: boolean;
  terminal_name: string;
  terminal_version: string;
}

export interface ScannerStatus {
  enabled: boolean;
  running: boolean;
  interval_minutes: number;
  last_started_at: string | null;
  last_completed_at: string | null;
  last_error: string | null;
  completed_scans: number;
  active_setups: number;
}

export interface WatchlistEntry {
  symbol: string;
  broker_symbol: string;
  enabled: boolean;
}

export interface SwingPoint {
  id: string;
  type: "HIGH" | "LOW";
  price: number;
  timestamp: string;
  confirmation_timestamp: string;
  evidence: string;
}

export interface StructureBreak {
  id: string;
  type: "BOS" | "CHOCH";
  direction: Direction;
  previous_direction: Direction;
  candle_timestamp: string;
  confirmation_timestamp: string;
  close: number;
  evidence: string;
}

export interface OrderBlock {
  id: string;
  timeframe: Timeframe;
  direction: Direction;
  lower_bound: number;
  upper_bound: number;
  candidate_timestamp: string;
  created_at: string;
  status: "ACTIVE" | "MITIGATED" | "INVALIDATED";
  evidence: string;
}

export interface FairValueGap {
  id: string;
  timeframe: Timeframe;
  direction: Direction;
  lower_bound: number;
  upper_bound: number;
  created_at: string;
  status: "ACTIVE" | "PARTIALLY_FILLED" | "FULLY_FILLED" | "INVALIDATED";
  evidence: string;
}

export interface SmcAnalysis {
  status: string;
  timeframe: Timeframe;
  swings: { swings: SwingPoint[] };
  structure_breaks: { events: StructureBreak[] };
  order_blocks: { candidates: OrderBlock[] };
  fair_value_gaps: { gaps: FairValueGap[] };
}

export interface Candle {
  symbol: string;
  timeframe: Timeframe;
  timestamp: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number | null;
}

export interface HistoricalData {
  status: string;
  symbol: string;
  timeframe: Timeframe;
  candles: Candle[];
  provider: string;
  retrieved_at: string;
  reason: string | null;
}

export interface PairHistoricalResponse {
  symbol: string;
  status: string;
  requested_at: string;
  timeframes: HistoricalData[];
  smc_analysis: SmcAnalysis[];
}

export interface TimeframeAnalysis {
  timeframe: Timeframe;
  role: "HIGHER" | "INTERMEDIATE" | "AREAS" | "CONFIRMATION";
  required: boolean;
  data_status: string;
  analysis_status: string;
  source: string;
  candle_count: number;
  latest_closed_timestamp: string | null;
  latest_closed_candle: Candle | null;
  direction: Direction | null;
  smc: SmcAnalysis | null;
  reason: string | null;
}

export interface TimeframeConflict {
  timeframe: Timeframe;
  role: string;
  higher_timeframe_direction: Direction;
  timeframe_direction: Direction;
  as_of: string;
  evidence: string;
}

export interface MultiTimeframeAnalysis {
  symbol: string;
  as_of: string;
  status:
    | "BULLISH_ALIGNMENT"
    | "BEARISH_ALIGNMENT"
    | "MIXED_STRUCTURE"
    | "INSUFFICIENT_DATA";
  timeframes: TimeframeAnalysis[];
  overview: {
    symbol: string;
    as_of: string;
    status: string;
    higher_timeframe: Timeframe;
    higher_timeframe_direction: Direction | null;
    latest_bos: StructureBreak[];
    latest_choch: StructureBreak[];
    relevant_swing_levels: SwingPoint[];
    active_order_blocks: OrderBlock[];
    active_fair_value_gaps: FairValueGap[];
    potential_support: unknown[];
    potential_resistance: unknown[];
    conflicts: TimeframeConflict[];
    evidence: string[];
    reason: string | null;
  };
}

export type SetupStatus =
  | "DETECTED"
  | "WAITING_CONFIRMATION"
  | "CONFIRMED"
  | "INVALIDATED"
  | "EXPIRED"
  | "REJECTED";

export interface RiskProposal {
  entry: number;
  stop_loss: number;
  take_profit: number;
  risk_percent: number;
}

export interface RiskAssessment {
  status: "VALID" | "INVALID" | "INSUFFICIENT_DATA" | "RISK_LIMIT_EXCEEDED";
  risk_reward_ratio: number | null;
  risk_percent: number | null;
  theoretical_monetary_risk: number | null;
  monetary_risk_currency: string | null;
  checks: { name: string; status: string; reason: string }[];
  rejection_reasons: string[];
}

export interface SetupSummary {
  id: string;
  symbol: string;
  broker_symbol: string;
  direction: "LONG" | "SHORT";
  status: SetupStatus;
  detected_at: string;
  last_seen_at: string;
  expires_at: string;
  risk_status: RiskAssessment["status"] | null;
  proposal: RiskProposal | null;
  reason: string;
  evidence: Record<string, unknown>;
}

export interface SetupEvent {
  status: SetupStatus;
  previous_status: SetupStatus | null;
  happened_at: string;
  reason: string;
  proposal: RiskProposal | null;
  risk_assessment: RiskAssessment | null;
}

export interface SetupHistoryItem extends SetupSummary {
  events: SetupEvent[];
}

export interface SetupHistoryResponse {
  setups: SetupHistoryItem[];
  limit: number;
  offset: number;
}

export interface ScanSymbolResult {
  symbol: string;
  broker_symbol: string;
  analysis: MultiTimeframeAnalysis | null;
  setup: SetupSummary | null;
  error: string | null;
}

export interface ScanResponse {
  id: string;
  status: "COMPLETE" | "INCOMPLETE";
  scanned_at: string;
  completed_at: string;
  results: ScanSymbolResult[];
  setups_detected: number;
}

export interface ManualAnalysisResponse {
  analysis_run_id: string;
  analysis: MultiTimeframeAnalysis;
  setup: SetupSummary | null;
}

export interface AgentResponse {
  decision: string;
  confidence: string;
  status: string;
  market_bias: string;
  timeframe_analysis: {
    timeframe: Timeframe;
    role: string;
    direction: Direction | null;
    explanation: string;
  }[];
  smc_evidence: {
    confirmed_bos: StructureBreak[];
    confirmed_choch: StructureBreak[];
    relevant_swings: SwingPoint[];
    active_order_blocks: OrderBlock[];
    active_fair_value_gaps: FairValueGap[];
  };
  confluences: string[];
  conflicting_signals: TimeframeConflict[];
  invalidation_conditions: string[];
  missing_confirmations: string[];
  possible_scenarios: { direction: Direction; description: string }[];
  beginner_friendly_explanation: string;
  risk_explanation: string;
}
