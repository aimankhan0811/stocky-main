# Stocky

Stocky is a local-first AI paper-trading lab for US daily/swing equity strategies. It uses a hierarchical LangGraph supervisor architecture for autonomous research and deterministic backend tools for data, validation, backtesting, risk checks, and paper trading.

## Structure

- `backend/` FastAPI + uv backend.
- `frontend/` React + TypeScript + Bun dashboard.
- `CORE_PRODUCT_IDEA.md` product reference.

## Backend

```bash
./sb
```

## Frontend

```bash
./sf
```

The default LLM provider is Kilo Gateway with `stepfun/step-3.5-flash:free`. If `KILO_API_KEY` is not set, the backend still works with deterministic local fallbacks for development and tests.

Paste your Kilo Gateway key into `backend/.env` when you are ready to use the autonomous LangGraph supervisor against the live model.
