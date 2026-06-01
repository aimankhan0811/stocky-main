export const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export type StrategySpec = {
  name: string;
  kind: "sma_cross" | "rsi_reversion" | "momentum_breakout";
  thesis: string;
  universe: string[];
  parameters: Record<string, number>;
  entry_rule: string;
  exit_rule: string;
  risk: {
    max_position_pct: number;
    max_drawdown_pct: number;
    stop_loss_pct?: number | null;
  };
};

export type Strategy = {
  id: number;
  name: string;
  status: string;
  spec: StrategySpec;
  rationale: string;
};

export type Backtest = {
  id: number;
  strategy_id: number;
  universe: string[];
  metrics: Record<string, number>;
  equity_curve: Array<{ date: string; equity: number }>;
  trades: Array<Record<string, string | number>>;
  score?: number;
};

export type Portfolio = {
  id: number;
  name: string;
  cash: number;
  initial_cash: number;
  equity: number;
  positions: Array<{
    symbol: string;
    quantity: number;
    average_price: number;
    last_price: number;
    market_value: number;
    unrealized_pnl: number;
  }>;
  orders: Array<{
    id: number;
    symbol: string;
    side: string;
    quantity: number;
    fill_price: number;
    created_at: string;
  }>;
};

export type AgentRun = {
  summary: string;
  strategy: Strategy | null;
  backtest: Backtest | null;
  notes: string[];
};

export type ChatWidget =
  | { type: "strategy_summary"; title: string; data: { strategy: Strategy } }
  | { type: "backtest_result"; title: string; data: { backtest: Backtest } }
  | { type: "equity_curve"; title: string; data: { backtest: Backtest } }
  | { type: "leaderboard"; title: string; data: { rows: Backtest[] } }
  | { type: "portfolio_snapshot"; title: string; data: { portfolio: Portfolio } }
  | {
      type: "order_proposal";
      title: string;
      data: { approval_id: number; portfolio: Portfolio; orders: Array<Record<string, string | number>> };
    }
  | { type: "audit_trail"; title: string; data: { rows: Array<Record<string, unknown>> } };

export type ChatEvent =
  | { type: "session"; data: { session: { id: number; title: string } } }
  | { type: "text_delta"; data: { text: string } }
  | { type: "progress"; data: { message: string } }
  | { type: "widget"; data: { widget: ChatWidget } }
  | {
      type: "action_required";
      data: { approval_id: number; action: string; summary: string };
    }
  | { type: "error"; data: { message: string } }
  | { type: "done"; data: { session_id: number } };

export type ChatSession = {
  id: number;
  title: string;
  messages: Array<{
    id: number;
    role: "user" | "assistant";
    text: string;
    parts: Array<{ type: string; widget?: ChatWidget; [key: string]: unknown }>;
    created_at: string;
  }>;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    ...init,
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || response.statusText);
  }
  return response.json() as Promise<T>;
}

export const api = {
  runAgent(prompt: string) {
    return request<AgentRun>("/api/agent/run", {
      method: "POST",
      body: JSON.stringify({ prompt }),
    });
  },
  leaderboard() {
    return request<Backtest[]>("/api/leaderboard");
  },
  strategies() {
    return request<Strategy[]>("/api/strategies");
  },
  backtests() {
    return request<Backtest[]>("/api/backtests");
  },
  portfolios() {
    return request<Portfolio[]>("/api/portfolios");
  },
  createPortfolio() {
    return request<Portfolio>("/api/portfolios", {
      method: "POST",
      body: JSON.stringify({ name: "Main Paper Portfolio", initial_cash: 100000 }),
    });
  },
  chatSession(sessionId: number) {
    return request<ChatSession>(`/api/chat/sessions/${sessionId}`);
  },
  resolveApproval(approvalId: number, approved: boolean) {
    return request<{
      approval_id: number;
      status: "approved" | "rejected" | "pending";
      result: Record<string, unknown>;
    }>(`/api/chat/approvals/${approvalId}`, {
      method: "POST",
      body: JSON.stringify({ approved }),
    });
  },
  async streamChat(
    payload: { message: string; session_id?: number | null; portfolio_id?: number | null },
    onEvent: (event: ChatEvent) => void,
  ) {
    const response = await fetch(`${API_URL}/api/chat/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok || !response.body) {
      const detail = await response.text();
      throw new Error(detail || response.statusText);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      buffer += decoder.decode(value ?? new Uint8Array(), { stream: !done });
      const chunks = buffer.split("\n\n");
      buffer = chunks.pop() ?? "";
      for (const chunk of chunks) {
        const dataLine = chunk.split("\n").find((line) => line.startsWith("data: "));
        if (!dataLine) continue;
        onEvent(JSON.parse(dataLine.slice(6)) as ChatEvent);
      }
      if (done) break;
    }
  },
};
