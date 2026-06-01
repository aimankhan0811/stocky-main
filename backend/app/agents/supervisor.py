from langgraph.prebuilt import create_react_agent
from langgraph_supervisor import create_supervisor
from sqlalchemy.orm import Session

from app.agents.llm import get_chat_model
from app.agents import tools as agent_tools
from app.schemas import AgentRunRequest, BacktestRequest, StrategyCreate
from app.services.backtest import backtest_to_schema, run_backtest
from app.services.strategy import create_strategy, default_strategy_from_prompt, strategy_to_schema


def _build_supervisor():
    model = get_chat_model()
    if model is None:
        return None

    market_research_agent = create_react_agent(
        model=model,
        tools=[agent_tools.screen_universe, agent_tools.fetch_price_data],
        name="market_research_agent",
        prompt="Review market universe, available data, and regime context. Use tools for data.",
    )
    strategy_designer_agent = create_react_agent(
        model=model,
        tools=[agent_tools.validate_strategy_spec],
        name="strategy_designer_agent",
        prompt="Generate structured long-only daily US stock StrategySpec JSON. Validate before returning.",
    )
    quant_validation_agent = create_react_agent(
        model=model,
        tools=[agent_tools.validate_strategy_spec, agent_tools.calculate_metrics],
        name="quant_validation_agent",
        prompt="Check strategy logic, lookahead risk, overfitting risk, and metric quality.",
    )
    backtest_agent = create_react_agent(
        model=model,
        tools=[agent_tools.run_backtest, agent_tools.calculate_metrics, agent_tools.rank_strategies],
        name="backtest_agent",
        prompt="Run deterministic backtests with tools and summarize results.",
    )
    risk_manager_agent = create_react_agent(
        model=model,
        tools=[agent_tools.calculate_metrics, agent_tools.get_portfolio_state],
        name="risk_manager_agent",
        prompt="Enforce drawdown, exposure, turnover, and sizing constraints.",
    )
    portfolio_manager_agent = create_react_agent(
        model=model,
        tools=[
            agent_tools.create_paper_portfolio,
            agent_tools.propose_rebalance,
            agent_tools.simulate_orders,
            agent_tools.get_portfolio_state,
        ],
        name="portfolio_manager_agent",
        prompt="Manage local paper portfolios. Never imply real-money execution.",
    )
    analyst_report_agent = create_react_agent(
        model=model,
        tools=[agent_tools.write_ai_note, agent_tools.get_audit_trail, agent_tools.rank_strategies],
        name="analyst_report_agent",
        prompt="Write concise research notes, strategy rationales, and portfolio briefs.",
    )

    workflow = create_supervisor(
        [
            market_research_agent,
            strategy_designer_agent,
            quant_validation_agent,
            backtest_agent,
            risk_manager_agent,
            portfolio_manager_agent,
            analyst_report_agent,
        ],
        model=model,
        prompt=(
            "You are fund_manager_supervisor for Stocky, a local AI paper-trading lab. "
            "Treat the chat interface as the primary product surface: keep final answers concise, "
            "state what happened, and let structured tool results drive the UI. "
            "Delegate to specialist agents. Use tools for all market data, validation, "
            "backtesting, portfolio state, paper orders, and audit notes. Do not execute "
            "arbitrary code. Do not provide financial advice; frame outputs as research. "
            "Never imply real-money execution, and ask for approval before simulated orders."
        ),
    )
    return workflow.compile()


def run_supervisor_task(db: Session, request: AgentRunRequest) -> dict:
    app = _build_supervisor()
    if app is not None:
        result = app.invoke({"messages": [{"role": "user", "content": request.prompt}]})
        content = result["messages"][-1].content
        return {"summary": content, "strategy": None, "backtest": None, "notes": [content]}

    # Local deterministic fallback keeps the product usable without a gateway key.
    spec = default_strategy_from_prompt(request.prompt)
    strategy = create_strategy(
        db,
        StrategyCreate(
            spec=spec,
            rationale="Deterministic fallback generated because KILO_API_KEY is not configured.",
        ),
    )
    backtest = run_backtest(
        db,
        BacktestRequest(
            strategy_id=strategy.id,
            universe=spec.universe,
            start=request.date_range.start,
            end=request.date_range.end,
        ),
    )
    metrics = backtest_to_schema(backtest)["metrics"]
    summary = (
        f"Created and backtested {spec.name}. "
        f"Sharpe {metrics['sharpe']:.2f}, CAGR {metrics['cagr']:.2%}, "
        f"max drawdown {metrics['max_drawdown']:.2%}. "
        "This is a local research simulation, not financial advice."
    )
    return {
        "summary": summary,
        "strategy": strategy_to_schema(strategy),
        "backtest": backtest_to_schema(backtest),
        "notes": [summary],
    }
