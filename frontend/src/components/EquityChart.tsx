import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import type { Backtest } from "../lib/api";
import { formatMoney } from "../lib/utils";
import { Panel } from "./ui";

type Props = {
  backtest?: Backtest;
};

const chartTheme = {
  accent: "#2dd4bf",
  background: "#111820",
  border: "#26313d",
  foreground: "#e7edf4",
  muted: "#94a3b8",
};

export function EquityChart({ backtest }: Props) {
  const data = backtest?.equity_curve ?? [];
  return (
    <Panel className="min-h-[320px]">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="text-base font-semibold">Equity Curve</h2>
          <p className="text-sm text-muted">
            {backtest ? `Backtest #${backtest.id}` : "Run an agent task to populate results"}
          </p>
        </div>
      </div>
      <div className="h-64">
        {data.length ? (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data}>
              <CartesianGrid stroke={chartTheme.border} strokeDasharray="3 3" vertical={false} />
              <XAxis
                axisLine={{ stroke: chartTheme.border }}
                dataKey="date"
                minTickGap={32}
                tick={{ fill: chartTheme.muted, fontSize: 11 }}
                tickLine={{ stroke: chartTheme.border }}
              />
              <YAxis
                axisLine={{ stroke: chartTheme.border }}
                tick={{ fill: chartTheme.muted, fontSize: 11 }}
                tickLine={{ stroke: chartTheme.border }}
                width={72}
                tickFormatter={(value) => formatMoney(Number(value))}
              />
              <Tooltip
                contentStyle={{
                  background: chartTheme.background,
                  border: `1px solid ${chartTheme.border}`,
                  borderRadius: 6,
                  color: chartTheme.foreground,
                }}
                labelStyle={{ color: chartTheme.muted }}
                formatter={(value) => formatMoney(Number(value))}
              />
              <Line type="monotone" dataKey="equity" stroke={chartTheme.accent} strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        ) : (
          <div className="flex h-full items-center justify-center rounded-md border border-dashed border-border text-sm text-muted">
            No backtest selected
          </div>
        )}
      </div>
    </Panel>
  );
}
