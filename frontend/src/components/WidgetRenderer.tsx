import { Check, X } from "lucide-react";

import type { ChatWidget } from "../lib/api";
import { formatMoney } from "../lib/utils";
import { EquityChart } from "./EquityChart";
import { Leaderboard } from "./Leaderboard";
import { PortfolioPanel } from "./PortfolioPanel";
import { StrategyDetail } from "./StrategyDetail";
import { Badge, Button, Panel } from "./ui";

type Props = {
  widget: ChatWidget;
  onSelectBacktest?: (backtestId: number) => void;
  onApproval?: (approvalId: number, approved: boolean) => void;
  resolvingApprovalId?: number | null;
};

export function WidgetRenderer({
  widget,
  onSelectBacktest,
  onApproval,
  resolvingApprovalId,
}: Props) {
  if (widget.type === "strategy_summary") {
    return <StrategyDetail strategy={widget.data.strategy} summary={widget.data.strategy.rationale} />;
  }

  if (widget.type === "backtest_result") {
    return (
      <StrategyDetail
        backtest={widget.data.backtest}
        summary={`Backtest #${widget.data.backtest.id} across ${widget.data.backtest.universe.join(", ")}.`}
      />
    );
  }

  if (widget.type === "equity_curve") {
    return <EquityChart backtest={widget.data.backtest} />;
  }

  if (widget.type === "leaderboard") {
    return (
      <Leaderboard
        rows={widget.data.rows}
        onSelect={(row) => onSelectBacktest?.(row.id)}
      />
    );
  }

  if (widget.type === "portfolio_snapshot") {
    return <PortfolioPanel portfolio={widget.data.portfolio} />;
  }

  if (widget.type === "order_proposal") {
    const { approval_id: approvalId, portfolio, orders } = widget.data;
    const isResolving = resolvingApprovalId === approvalId;
    return (
      <Panel>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold">Paper Order Approval</h2>
            <p className="text-sm text-muted">
              {portfolio.name} has {formatMoney(portfolio.cash)} cash available.
            </p>
          </div>
          <Badge>Approval required</Badge>
        </div>
        <div className="space-y-2">
          {orders.length ? (
            orders.map((order, index) => (
              <div
                key={`${order.symbol}-${index}`}
                className="grid grid-cols-[1fr_auto_auto] items-center gap-3 rounded-md border border-border p-3 text-sm"
              >
                <span className="font-medium">{String(order.symbol)}</span>
                <span className="capitalize text-muted">{String(order.side)}</span>
                <span>{String(order.quantity)} shares</span>
              </div>
            ))
          ) : (
            <div className="rounded-md border border-dashed border-border p-4 text-sm text-muted">
              No paper orders are needed for this proposal.
            </div>
          )}
        </div>
        <div className="mt-4 flex flex-wrap justify-end gap-2">
          <Button
            className="border-border bg-background text-foreground hover:border-danger hover:bg-panel hover:text-danger"
            disabled={isResolving}
            onClick={() => onApproval?.(approvalId, false)}
          >
            <X className="h-4 w-4" />
            Reject
          </Button>
          <Button disabled={isResolving || !orders.length} onClick={() => onApproval?.(approvalId, true)}>
            <Check className="h-4 w-4" />
            Approve
          </Button>
        </div>
      </Panel>
    );
  }

  if (widget.type === "audit_trail") {
    return (
      <Panel>
        <h2 className="mb-3 text-base font-semibold">{widget.title}</h2>
        <div className="space-y-2">
          {widget.data.rows.map((row, index) => (
            <div key={index} className="rounded-md border border-border p-3 text-sm">
              <p className="font-medium">{String(row.action ?? "Audit event")}</p>
              <p className="mt-1 text-xs text-muted">{String(row.created_at ?? "")}</p>
            </div>
          ))}
        </div>
      </Panel>
    );
  }

  const unknownWidget = widget as { title?: string };
  return (
    <Panel>
      <h2 className="text-base font-semibold">{unknownWidget.title || "Unsupported widget"}</h2>
      <p className="mt-2 text-sm text-muted">This chat widget is not supported by this client yet.</p>
    </Panel>
  );
}
