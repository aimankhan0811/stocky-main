import type { AgentRun, Backtest, Strategy } from "../lib/api";
import { formatPercent } from "../lib/utils";
import { Badge, Panel } from "./ui";

type Props = {
  result?: AgentRun | null;
  strategy?: Strategy | null;
  summary?: string;
  backtest?: Backtest;
};

export function StrategyDetail({ result = null, strategy: strategyProp, summary, backtest }: Props) {
  const strategy = strategyProp ?? result?.strategy;
  const activeBacktest = backtest ?? result?.backtest ?? undefined;

  return (
    <Panel>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <h2 className="text-base font-semibold">{strategy?.name ?? "Research Notes"}</h2>
        {strategy ? <Badge>{strategy.spec.kind}</Badge> : null}
      </div>
      <p className="text-sm leading-6 text-muted">
        {summary ?? result?.summary ?? "Ask the supervisor to generate, validate, and backtest a strategy."}
      </p>
      {strategy ? (
        <div className="mt-4 grid gap-3 md:grid-cols-3">
          <Info label="Universe" value={strategy.spec.universe.join(", ")} />
          <Info label="Entry" value={strategy.spec.entry_rule} />
          <Info label="Exit" value={strategy.spec.exit_rule} />
        </div>
      ) : null}
      {activeBacktest ? (
        <div className="mt-4 grid gap-3 md:grid-cols-4">
          <Info label="Sharpe" value={activeBacktest.metrics.sharpe?.toFixed(2) ?? "0.00"} />
          <Info label="CAGR" value={formatPercent(activeBacktest.metrics.cagr)} />
          <Info label="Max DD" value={formatPercent(activeBacktest.metrics.max_drawdown)} />
          <Info label="Trades" value={String(activeBacktest.trades.length)} />
        </div>
      ) : null}
    </Panel>
  );
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-border p-3">
      <p className="text-xs font-medium uppercase text-muted">{label}</p>
      <p className="mt-1 text-sm">{value}</p>
    </div>
  );
}
