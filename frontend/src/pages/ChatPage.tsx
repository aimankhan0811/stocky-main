import { useQueryClient } from "@tanstack/react-query";
import { Bot, Loader2, SendHorizonal, User } from "lucide-react";
import { FormEvent, useMemo, useRef, useState } from "react";

import { WidgetRenderer } from "../components/WidgetRenderer";
import { api, type ChatEvent, type ChatWidget } from "../lib/api";
import { cn } from "../lib/utils";

type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  text: string;
  widgets: ChatWidget[];
};

const STARTERS = [
  "Generate and backtest an RSI mean reversion strategy for liquid US tech stocks.",
  "Show my paper portfolio.",
  "Generate a strategy and propose a rebalance order.",
];

export function ChatPage() {
  const [input, setInput] = useState(STARTERS[0]);
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "welcome",
      role: "assistant",
      text: "Tell me what you want to research, backtest, compare, or prepare for paper trading.",
      widgets: [],
    },
  ]);
  const [progress, setProgress] = useState<string | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [resolvingApprovalId, setResolvingApprovalId] = useState<number | null>(null);
  const activeAssistantId = useRef<string | null>(null);
  const queryClient = useQueryClient();

  const canSend = input.trim().length > 0 && !isStreaming;
  const lastWidgets = useMemo(() => messages.flatMap((message) => message.widgets), [messages]);

  const patchAssistant = (patch: Partial<ChatMessage>) => {
    const targetId = activeAssistantId.current;
    if (!targetId) return;
    setMessages((current) =>
      current.map((message) =>
        message.id === targetId
          ? {
              ...message,
              ...patch,
              text: patch.text ?? message.text,
              widgets: patch.widgets ?? message.widgets,
            }
          : message,
      ),
    );
  };

  const handleEvent = (event: ChatEvent) => {
    if (event.type === "session") {
      setSessionId(event.data.session.id);
      return;
    }
    if (event.type === "progress") {
      setProgress(event.data.message);
      return;
    }
    if (event.type === "text_delta") {
      setProgress(null);
      patchAssistantText(event.data.text);
      return;
    }
    if (event.type === "widget") {
      setProgress(null);
      const targetId = activeAssistantId.current;
      if (!targetId) return;
      setMessages((current) =>
        current.map((message) =>
          message.id === targetId
            ? { ...message, widgets: [...message.widgets, event.data.widget] }
            : message,
        ),
      );
      return;
    }
    if (event.type === "error") {
      setProgress(null);
      patchAssistantText(`I hit an error: ${event.data.message}`);
      return;
    }
    if (event.type === "done") {
      setProgress(null);
      void queryClient.invalidateQueries({ queryKey: ["leaderboard"] });
      void queryClient.invalidateQueries({ queryKey: ["backtests"] });
      void queryClient.invalidateQueries({ queryKey: ["strategies"] });
      void queryClient.invalidateQueries({ queryKey: ["portfolios"] });
    }
  };

  const patchAssistantText = (delta: string) => {
    const targetId = activeAssistantId.current;
    if (!targetId) return;
    setMessages((current) =>
      current.map((message) =>
        message.id === targetId ? { ...message, text: `${message.text}${delta}` } : message,
      ),
    );
  };

  const submitPrompt = async (prompt: string) => {
    const trimmed = prompt.trim();
    if (!trimmed || isStreaming) return;
    const userId = crypto.randomUUID();
    const assistantId = crypto.randomUUID();
    activeAssistantId.current = assistantId;
    setMessages((current) => [
      ...current,
      { id: userId, role: "user", text: trimmed, widgets: [] },
      { id: assistantId, role: "assistant", text: "", widgets: [] },
    ]);
    setInput("");
    setIsStreaming(true);
    setProgress("Starting chat turn");
    try {
      await api.streamChat({ message: trimmed, session_id: sessionId }, handleEvent);
    } catch (error) {
      const message = error instanceof Error ? error.message : "Unknown streaming error";
      patchAssistant({ text: `I could not complete that request: ${message}` });
    } finally {
      activeAssistantId.current = null;
      setIsStreaming(false);
      setProgress(null);
    }
  };

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    void submitPrompt(input);
  };

  const handleApproval = async (approvalId: number, approved: boolean) => {
    setResolvingApprovalId(approvalId);
    try {
      const result = await api.resolveApproval(approvalId, approved);
      const text =
        result.status === "approved"
          ? "Approved. The paper orders were simulated and the portfolio has been updated."
          : "Rejected. No paper orders were simulated.";
      setMessages((current) => [
        ...current,
        { id: crypto.randomUUID(), role: "assistant", text, widgets: [] },
      ]);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["portfolios"] }),
        queryClient.invalidateQueries({ queryKey: ["leaderboard"] }),
      ]);
    } finally {
      setResolvingApprovalId(null);
    }
  };

  return (
    <div className="mx-auto flex min-h-[calc(100vh-73px)] w-full max-w-5xl flex-col px-4 py-4">
      <div className="flex-1 space-y-4 pb-4">
        {messages.map((message) => (
          <ChatBubble
            key={message.id}
            message={message}
            onApproval={handleApproval}
            resolvingApprovalId={resolvingApprovalId}
          />
        ))}
        {progress ? (
          <div className="flex items-center gap-2 pl-11 text-sm text-muted">
            <Loader2 className="h-4 w-4 animate-spin" />
            {progress}
          </div>
        ) : null}
      </div>

      <div className="sticky bottom-0 border-t border-border bg-background py-4">
        {!lastWidgets.length ? (
          <div className="mb-3 flex flex-wrap gap-2">
            {STARTERS.map((starter) => (
              <button
                key={starter}
                className="rounded-md border border-border bg-panel px-3 py-2 text-left text-xs text-muted transition hover:border-accent hover:text-foreground"
                onClick={() => setInput(starter)}
              >
                {starter}
              </button>
            ))}
          </div>
        ) : null}
        <form className="flex items-end gap-2" onSubmit={onSubmit}>
          <textarea
            className="max-h-40 min-h-12 flex-1 resize-none rounded-md border border-border bg-panel p-3 text-sm text-foreground outline-none placeholder:text-muted focus:border-accent"
            value={input}
            placeholder="Ask Stocky to research, backtest, compare, brief, or prepare paper trades..."
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                void submitPrompt(input);
              }
            }}
          />
          <button
            className="inline-flex h-12 w-12 items-center justify-center rounded-md border border-accent bg-accent text-background transition hover:bg-teal-300 disabled:cursor-not-allowed disabled:opacity-60"
            disabled={!canSend}
            title="Send"
            type="submit"
          >
            {isStreaming ? <Loader2 className="h-5 w-5 animate-spin" /> : <SendHorizonal className="h-5 w-5" />}
          </button>
        </form>
      </div>
    </div>
  );
}

function ChatBubble({
  message,
  onApproval,
  resolvingApprovalId,
}: {
  message: ChatMessage;
  onApproval: (approvalId: number, approved: boolean) => void;
  resolvingApprovalId: number | null;
}) {
  const isUser = message.role === "user";
  return (
    <div className={cn("flex gap-3", isUser ? "justify-end" : "justify-start")}>
      {!isUser ? (
        <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-accent text-background">
          <Bot className="h-4 w-4" />
        </div>
      ) : null}
      <div className={cn("max-w-[min(100%,760px)] space-y-3", isUser ? "items-end" : "items-start")}>
        {message.text ? (
          <div
            className={cn(
              "rounded-lg border px-4 py-3 text-sm leading-6",
              isUser
                ? "border-accent bg-accent text-background"
                : "border-border bg-panel text-foreground shadow-panel",
            )}
          >
            {message.text}
          </div>
        ) : null}
        {message.widgets.map((widget, index) => (
          <WidgetRenderer
            key={`${widget.type}-${index}`}
            widget={widget}
            resolvingApprovalId={resolvingApprovalId}
            onApproval={onApproval}
          />
        ))}
      </div>
      {isUser ? (
        <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-border bg-panel">
          <User className="h-4 w-4" />
        </div>
      ) : null}
    </div>
  );
}
