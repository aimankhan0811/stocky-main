import { Bot, BriefcaseBusiness, FlaskConical } from "lucide-react";
import { NavLink, Route, Routes } from "react-router-dom";

import { cn } from "./lib/utils";
import { ChatPage } from "./pages/ChatPage";
import { PortfolioPage } from "./pages/PortfolioPage";
import { ResearchPage } from "./pages/ResearchPage";

const navItems = [
  { to: "/", label: "Chat", icon: Bot },
  { to: "/research", label: "Research", icon: FlaskConical },
  { to: "/portfolio", label: "Portfolio", icon: BriefcaseBusiness },
];

export function App() {
  return (
    <main className="min-h-screen bg-background">
      <header className="border-b border-border bg-panel">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-5 py-4">
          <div>
            <h1 className="text-xl font-semibold tracking-normal">Stocky</h1>
            <p className="text-sm text-muted">Chat-first AI paper-trading lab</p>
          </div>
          <nav className="flex items-center gap-1 rounded-md border border-border bg-background p-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  className={({ isActive }) =>
                    cn(
                      "inline-flex h-9 items-center gap-2 rounded-md px-3 text-sm font-medium text-muted transition hover:text-foreground",
                      isActive && "bg-panel text-foreground shadow-panel",
                    )
                  }
                  end={item.to === "/"}
                  to={item.to}
                >
                  <Icon className="h-4 w-4" />
                  {item.label}
                </NavLink>
              );
            })}
          </nav>
        </div>
      </header>

      <Routes>
        <Route element={<ChatPage />} path="/" />
        <Route element={<ResearchPage />} path="/research" />
        <Route element={<PortfolioPage />} path="/portfolio" />
      </Routes>
    </main>
  );
}
