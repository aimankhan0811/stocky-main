Since `/home/harsha/stocky` is empty, we can shape this cleanly. Given your choices: **US stocks**, **daily/swing strategies**, and **AI-generated strategies**, I’d brainstorm it as a paper-trading “AI fund lab.”

**Core Product Idea**

An AI system that generates trading hypotheses, turns them into explicit strategy rules, backtests them, ranks them, and then paper-trades the best candidates under risk limits. The important thing: the AI can be creative, but the system should be auditable and rule-based once a strategy is accepted.

**Feature Buckets**

1. **Market Data Layer**
   - Daily OHLCV data for US equities.
   - Corporate actions support: splits, dividends, symbol changes.
   - Universe filters: S&P 500, NASDAQ 100, large-cap, high-volume stocks.
   - Optional fundamentals later: earnings, revenue growth, valuation ratios.
   - Optional news/sentiment later.

2. **AI Strategy Generator**
   - User gives a broad prompt like: “Find mean-reversion strategies for liquid tech stocks.”
   - AI generates structured strategy ideas:
     - thesis
     - entry rules
     - exit rules
     - risk rules
     - target universe
     - expected failure modes
   - Strategies should be converted into a constrained internal format, not arbitrary code at first.
   - AI also explains why each strategy might work.

3. **Backtesting Engine**
   - Daily-bar backtests.
   - Long-only first, then long/short later.
   - Transaction costs, slippage, position sizing.
   - Benchmarks against SPY and equal-weight universe.
   - Metrics:
     - CAGR
     - Sharpe
     - Sortino
     - max drawdown
     - win rate
     - turnover
     - exposure
     - average holding period

4. **Strategy Leaderboard**
   - Rank generated strategies by risk-adjusted performance.
   - Show overfit warnings.
   - Compare in-sample vs out-of-sample performance.
   - Track strategy versions.
   - Keep AI rationale attached to each version.

5. **Paper Trading Portfolio**
   - Daily paper execution.
   - Simulated order fills.
   - Portfolio ledger with cash, positions, P&L, exposure.
   - Rebalance queue: “these trades would be placed today.”
   - Manual approval toggle or fully simulated mode.

6. **Risk Management**
   - Max position size per ticker.
   - Max sector exposure.
   - Max daily turnover.
   - Max drawdown pause.
   - Stop-loss / trailing stop options.
   - “Kill switch” if strategy behavior diverges from backtest assumptions.

7. **AI Analyst / PM Layer**
   - Daily morning brief:
     - market regime
     - active positions
     - today’s candidate trades
     - risks
   - End-of-day review:
     - what changed
     - why positions gained/lost
     - whether strategy assumptions still hold
   - Strategy critique: “Why might this backtest be lying?”

8. **Dashboard**
   - Portfolio performance chart.
   - Strategy leaderboard.
   - Current holdings.
   - Pending paper trades.
   - AI-generated research notes.
   - Drawdown/risk panel.

**Strong MVP**

For a first build, I’d keep it tight:

- US stocks only.
- Daily OHLCV only.
- Long-only strategies.
- AI generates strategies in a structured JSON format.
- Backtester evaluates them.
- Top strategies can be added to a paper portfolio.
- Dashboard shows performance, trades, and rationale.

That gives us something real without immediately drowning in broker APIs, intraday data, options complexity, or compliance-heavy automation.
