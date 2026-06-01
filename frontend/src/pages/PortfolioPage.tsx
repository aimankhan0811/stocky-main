import { PortfolioPanel } from "../components/PortfolioPanel";

export function PortfolioPage() {
  return (
    <div className="mx-auto max-w-5xl px-5 py-5">
      <div className="mb-4">
        <h1 className="text-xl font-semibold tracking-normal">Portfolio</h1>
        <p className="text-sm text-muted">Paper portfolio state, positions, and simulated orders</p>
      </div>
      <PortfolioPanel />
    </div>
  );
}
