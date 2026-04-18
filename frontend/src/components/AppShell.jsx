import { Link, NavLink } from "react-router-dom";

import { useAuth } from "../context/AuthContext";

const NAV_ITEMS = [
  { label: "Dashboard", to: "/" },
  { label: "Observability", to: "/observability" },
  { label: "Admin", to: "/admin" },
];

export function AppShell({ children }) {
  const { user, logout } = useAuth();

  return (
    <div className="min-h-screen px-4 py-6 md:px-8">
      <div className="mx-auto max-w-7xl">
        <header className="glass-panel mb-6 flex flex-col gap-5 px-6 py-5 md:flex-row md:items-center md:justify-between">
          <div>
            <Link to="/" className="font-display text-3xl tracking-tight text-ink">
              DeepFrog Workflow Agent
            </Link>
            <p className="mt-1 max-w-2xl text-sm text-slate-600">
              Natural-language automation with Claude tool-use, queue-backed workers, encrypted PII,
              and full execution traces.
            </p>
          </div>
          <div className="flex flex-col gap-4 md:items-end">
            <nav className="flex flex-wrap gap-2">
              {NAV_ITEMS.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className={({ isActive }) =>
                    `rounded-full px-4 py-2 text-sm font-semibold transition ${
                      isActive ? "bg-ink text-white" : "bg-white text-slate-600 hover:bg-slate-100"
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </nav>
            <div className="flex items-center gap-3">
              <span className="rounded-full bg-mist px-3 py-1 text-sm font-medium text-accent">
                {user?.masked_email}
              </span>
              <button
                type="button"
                onClick={logout}
                className="rounded-full bg-ink px-4 py-2 text-sm font-semibold text-white"
              >
                Log out
              </button>
            </div>
          </div>
        </header>
        {children}
      </div>
    </div>
  );
}
