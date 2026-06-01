import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import "@testing-library/jest-dom/vitest";
import { render } from "@testing-library/react";
import { JSDOM } from "jsdom";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { App } from "./App";
import { WidgetRenderer } from "./components/WidgetRenderer";
import type { Backtest, ChatWidget, Portfolio, Strategy } from "./lib/api";

const dom = new JSDOM("<!doctype html><html><body></body></html>", {
  url: "http://localhost/",
});
Object.defineProperty(globalThis, "window", { value: dom.window });
Object.defineProperty(globalThis, "document", { value: dom.window.document });
Object.defineProperty(globalThis, "navigator", { value: dom.window.navigator });
Object.defineProperty(globalThis, "HTMLElement", { value: dom.window.HTMLElement });
Object.defineProperty(globalThis, "SVGElement", { value: dom.window.SVGElement });
Object.defineProperty(globalThis, "ResizeObserver", {
  value: class ResizeObserver {
    observe() {}
    unobserve() {}
    disconnect() {}
  },
});

function renderWithProviders(route = "/") {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <MemoryRouter initialEntries={[route]}>
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    </MemoryRouter>,
  );
}

function renderWidget(widget: ChatWidget, onApproval = vi.fn()) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <WidgetRenderer widget={widget} onApproval={onApproval} />
    </QueryClientProvider>,
  );
}

const strategy: Strategy = {
  id: 1,
  name: "RSI Mean Reversion",
  status: "validated",
  rationale: "Created by test.",
  spec: {
    name: "RSI Mean Reversion",
    kind: "rsi_reversion",
    thesis: "Oversold liquid stocks may rebound over short horizons.",
    universe: ["AAPL", "MSFT"],
    parameters: { rsi_window: 14, entry_rsi: 30, exit_rsi: 55 },
    entry_rule: "RSI below 30",
    exit_rule: "RSI above 55",
    risk: { max_position_pct: 0.1, max_drawdown_pct: 0.2 },
  },
};

const backtest: Backtest = {
  id: 2,
  strategy_id: 1,
  universe: ["AAPL", "MSFT"],
  metrics: { sharpe: 1.2, cagr: 0.15, max_drawdown: -0.08 },
  equity_curve: [
    { date: "2024-01-01", equity: 100000 },
    { date: "2024-01-02", equity: 101000 },
  ],
  trades: [],
};

const portfolio: Portfolio = {
  id: 1,
  name: "Main Paper Portfolio",
  cash: 100000,
  initial_cash: 100000,
  equity: 100000,
  positions: [],
  orders: [],
};

describe("App", () => {
  it("renders chat as the main page", () => {
    const view = renderWithProviders("/");

    expect(view.getByText("Stocky")).toBeInTheDocument();
    expect(view.getByText("Chat-first AI paper-trading lab")).toBeInTheDocument();
    expect(view.getByText(/Tell me what you want to research/)).toBeInTheDocument();
  });

  it("renders the research page", () => {
    const view = renderWithProviders("/research");

    expect(view.getByRole("heading", { name: "Research" })).toBeInTheDocument();
    expect(view.getByText("Strategy Leaderboard")).toBeInTheDocument();
  });

  it("renders the portfolio page", () => {
    const view = renderWithProviders("/portfolio");

    expect(view.getByRole("heading", { name: "Portfolio" })).toBeInTheDocument();
    expect(view.getByText("Paper Portfolio")).toBeInTheDocument();
  });
});

describe("WidgetRenderer", () => {
  it("renders supported chat widgets and approval controls", () => {
    const onApproval = vi.fn();
    const widgets: ChatWidget[] = [
      { type: "strategy_summary", title: "Strategy", data: { strategy } },
      { type: "backtest_result", title: "Backtest", data: { backtest } },
      { type: "equity_curve", title: "Curve", data: { backtest } },
      { type: "leaderboard", title: "Leaderboard", data: { rows: [backtest] } },
      { type: "portfolio_snapshot", title: "Portfolio", data: { portfolio } },
      {
        type: "order_proposal",
        title: "Orders",
        data: {
          approval_id: 7,
          portfolio,
          orders: [{ symbol: "SPY", side: "buy", quantity: 3 }],
        },
      },
      { type: "audit_trail", title: "Audit", data: { rows: [{ action: "created" }] } },
    ];

    for (const widget of widgets) {
      const { unmount } = renderWidget(widget, onApproval);
      expect(document.body.textContent?.length).toBeGreaterThan(0);
      unmount();
    }
  });

  it("renders unknown widget fallback", () => {
    const view = renderWidget(
      { type: "unknown", title: "Mystery", data: {} } as unknown as ChatWidget,
    );

    expect(view.getByText("Mystery")).toBeInTheDocument();
    expect(view.getByText(/not supported/)).toBeInTheDocument();
  });
});
