import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BriefcaseBusiness, Plus } from "lucide-react";

import { api, type Portfolio } from "../lib/api";
import { formatMoney } from "../lib/utils";
import { Button, Panel } from "./ui";

type Props = {
  portfolio?: Portfolio;
};

export function PortfolioPanel({ portfolio: providedPortfolio }: Props) {
  const queryClient = useQueryClient();
  const portfolios = useQuery({
    queryKey: ["portfolios"],
    queryFn: api.portfolios,
    enabled: !providedPortfolio,
  });
  const create = useMutation({
    mutationFn: api.createPortfolio,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["portfolios"] }),
  });
  const portfolio = providedPortfolio ?? portfolios.data?.[0];

  return (
    <Panel className="min-h-[320px]">
      <div className="mb-4 flex items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <BriefcaseBusiness className="h-5 w-5 text-accent" />
          <h2 className="text-base font-semibold">Paper Portfolio</h2>
        </div>
        {providedPortfolio ? null : (
          <Button className="h-8" disabled={create.isPending} onClick={() => create.mutate()}>
            <Plus className="h-4 w-4" />
            New
          </Button>
        )}
      </div>
      {portfolio ? (
        <div>
          <div className="grid grid-cols-3 gap-2">
            <Metric label="Equity" value={formatMoney(portfolio.equity)} />
            <Metric label="Cash" value={formatMoney(portfolio.cash)} />
            <Metric label="Orders" value={String(portfolio.orders.length)} />
          </div>
          <h3 className="mb-2 mt-5 text-sm font-semibold">Positions</h3>
          <div className="space-y-2">
            {portfolio.positions.length ? (
              portfolio.positions.map((position) => (
                <div
                  key={position.symbol}
                  className="grid grid-cols-[1fr_auto] rounded-md border border-border p-3 text-sm"
                >
                  <span className="font-medium">{position.symbol}</span>
                  <span>{formatMoney(position.market_value)}</span>
                  <span className="text-xs text-muted">{position.quantity} shares</span>
                  <span className="text-xs text-muted">{formatMoney(position.unrealized_pnl)}</span>
                </div>
              ))
            ) : (
              <div className="rounded-md border border-dashed border-border p-6 text-center text-sm text-muted">
                No positions yet
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="rounded-md border border-dashed border-border p-6 text-center text-sm text-muted">
          Create a paper portfolio to start tracking simulated trades
        </div>
      )}
    </Panel>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-border p-3">
      <p className="text-xs text-muted">{label}</p>
      <p className="mt-1 text-sm font-semibold">{value}</p>
    </div>
  );
}
