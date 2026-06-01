import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Bot, SendHorizonal } from "lucide-react";
import { useState } from "react";

import { api, type AgentRun } from "../lib/api";
import { Button, Panel } from "./ui";

type Props = {
  onResult: (result: AgentRun) => void;
};

export function AgentConsole({ onResult }: Props) {
  const [prompt, setPrompt] = useState(
    "Generate and backtest a daily RSI mean reversion strategy for liquid US tech stocks.",
  );
  const queryClient = useQueryClient();
  const mutation = useMutation({
    mutationFn: api.runAgent,
    onSuccess: async (result) => {
      onResult(result);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["leaderboard"] }),
        queryClient.invalidateQueries({ queryKey: ["strategies"] }),
        queryClient.invalidateQueries({ queryKey: ["backtests"] }),
      ]);
    },
  });

  return (
    <Panel className="min-h-[224px]">
      <div className="mb-3 flex items-center gap-2">
        <Bot className="h-5 w-5 text-accent" />
        <h2 className="text-base font-semibold">Fund Manager Supervisor</h2>
      </div>
      <textarea
        className="min-h-[104px] w-full resize-none rounded-md border border-border bg-background p-3 text-sm text-foreground outline-none placeholder:text-muted focus:border-accent"
        value={prompt}
        onChange={(event) => setPrompt(event.target.value)}
      />
      <div className="mt-3 flex items-center justify-between gap-3">
        <p className="text-xs text-muted">
          Delegates to specialist agents when `KILO_API_KEY` is configured.
        </p>
        <Button disabled={mutation.isPending} onClick={() => mutation.mutate(prompt)}>
          <SendHorizonal className="h-4 w-4" />
          {mutation.isPending ? "Running" : "Run"}
        </Button>
      </div>
      {mutation.error ? (
        <p className="mt-3 text-sm text-danger">{mutation.error.message}</p>
      ) : null}
    </Panel>
  );
}
