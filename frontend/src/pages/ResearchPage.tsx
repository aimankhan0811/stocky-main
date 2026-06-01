import { useQuery } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import { useMemo } from "react";

import { EquityChart } from "../components/EquityChart";
import { Leaderboard } from "../components/Leaderboard";
import { StrategyDetail } from "../components/StrategyDetail";
import { IconButton } from "../components/ui";
import { api, type Backtest } from "../lib/api";
import { useUiStore } from "../store/useUiStore";

export function ResearchPage() {
  const selectedBacktestId = useUiStore((state) => state.selectedBacktestId);
  const setSelectedBacktestId = useUiStore((state) => state.setSelectedBacktestId);
  const leaderboard = useQuery({ queryKey: ["leaderboard"], queryFn: api.leaderboard });
  const backtests = useQuery({ queryKey: ["backtests"], queryFn: api.backtests });
  const selectedBacktest = useMemo(() => {
    const rows = backtests.data ?? [];
    return rows.find((row) => row.id === selectedBacktestId) ?? rows[0];
  }, [backtests.data, selectedBacktestId]);

  const refresh = () => {
    void leaderboard.refetch();
    void backtests.refetch();
  };

  return (
    <div className="mx-auto grid max-w-7xl gap-4 px-5 py-5 lg:grid-cols-[0.9fr_1.1fr]">
      <div className="flex items-center justify-between lg:col-span-2">
        <div>
          <h1 className="text-xl font-semibold tracking-normal">Research</h1>
          <p className="text-sm text-muted">Strategies, backtests, rankings, and equity curves</p>
        </div>
        <IconButton title="Refresh research" onClick={refresh}>
          <RefreshCw className="h-4 w-4" />
        </IconButton>
      </div>
      <Leaderboard
        rows={leaderboard.data ?? []}
        onSelect={(row: Backtest) => setSelectedBacktestId(row.id)}
      />
      <StrategyDetail backtest={selectedBacktest} />
      <div className="lg:col-span-2">
        <EquityChart backtest={selectedBacktest} />
      </div>
    </div>
  );
}
