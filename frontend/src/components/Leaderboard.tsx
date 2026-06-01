import { Activity, TrendingUp } from "lucide-react";

import type { Backtest } from "../lib/api";
import { formatPercent } from "../lib/utils";
import { Badge, Panel } from "./ui";

type Props = {
  rows: Backtest[];
  onSelect: (row: Backtest) => void;
};

export function Leaderboard({ rows, onSelect }: Props) {
  return (
    <Panel className="min-h-[320px]">
      <div className="mb-4 flex items-center gap-2">
        <TrendingUp className="h-5 w-5 text-accent" />
        <h2 className="text-base font-semibold">Strategy Leaderboard</h2>
      </div>
      <div className="space-y-2">
        {rows.length ? (
          rows.map((row) => (
            <button
              key={row.id}
              className="grid w-full grid-cols-[1fr_auto] gap-3 rounded-md border border-border p-3 text-left transition hover:border-accent"
              onClick={() => onSelect(row)}
            >
              <div>
                <div className="flex items-center gap-2">
                  <Activity className="h-4 w-4 text-muted" />
                  <span className="text-sm font-medium">Backtest #{row.id}</span>
                </div>
                <p className="mt-1 text-xs text-muted">
                  Sharpe {row.metrics.sharpe?.toFixed(2) ?? "0.00"} · CAGR{" "}
                  {formatPercent(row.metrics.cagr)} · Max DD {formatPercent(row.metrics.max_drawdown)}
                </p>
              </div>
              <Badge>{row.universe.slice(0, 3).join(", ")}</Badge>
            </button>
          ))
        ) : (
          <div className="rounded-md border border-dashed border-border p-6 text-center text-sm text-muted">
            No ranked backtests yet
          </div>
        )}
      </div>
    </Panel>
  );
}

