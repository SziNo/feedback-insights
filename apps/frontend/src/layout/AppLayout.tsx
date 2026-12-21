import { useMutation, useQueryClient } from "@tanstack/react-query";
import { NavLink, Outlet, useNavigate } from "react-router";
import { api } from "../api/client";
import { clearSession, useSession } from "../auth/session";
import { Badge } from "../ui/Badge";
import { Button } from "../ui/Button";
import { cx } from "../ui/cx";

const NAV = [{ to: "/feedback", label: "Feedback" }] as const;

function navClass({ isActive }: { isActive: boolean }) {
  return cx(
    "rounded-md px-3 py-1.5 text-sm font-medium",
    isActive
      ? "bg-accent-soft text-accent-strong"
      : "text-muted hover:text-ink",
  );
}

export function AppLayout() {
  const session = useSession();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const user = session.data?.user;

  const logout = useMutation({
    mutationFn: () => api("/auth/logout", { method: "POST" }),
    // Forget the session locally even if the server could not be reached:
    // the user asked to leave.
    onSettled: () => {
      clearSession(queryClient);
      void navigate("/login", { replace: true });
    },
  });

  return (
    <div className="min-h-screen">
      {/* The first Tab stop: keyboard users skip the navigation. */}
      <a
        href="#main"
        className="sr-only rounded-md bg-surface px-3 py-2 focus:not-sr-only focus:absolute focus:top-2 focus:left-2"
      >
        Skip to content
      </a>
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-4 px-4 py-3">
          <span className="font-semibold">Feedback Insights</span>
          {user && !user.mustChangePassword && (
            <nav aria-label="Main" className="flex gap-1">
              {NAV.map((item) => (
                <NavLink key={item.to} to={item.to} className={navClass}>
                  {item.label}
                </NavLink>
              ))}
            </nav>
          )}
          <div className="ml-auto flex items-center gap-3 text-sm">
            {user && (
              <>
                <span>
                  {user.username} <Badge tone="plain">{user.role}</Badge>
                </span>
                {!user.mustChangePassword && (
                  <NavLink to="/password" className={navClass}>
                    Password
                  </NavLink>
                )}
              </>
            )}
            <Button
              size="sm"
              onClick={() => {
                logout.mutate();
              }}
              disabled={logout.isPending}
            >
              Log out
            </Button>
          </div>
        </div>
      </header>
      <main
        id="main"
        tabIndex={-1}
        className="mx-auto max-w-7xl px-4 py-6 focus:outline-none"
      >
        <Outlet />
      </main>
    </div>
  );
}
