// components/layout/Header.tsx
import { useEffect, useRef, useState } from "react";
import { NavLink } from "react-router-dom";
import { ChevronDown, User, LogOut, School, SparklesIcon, RefreshCcw } from "lucide-react";

interface HeaderProps {
  admin?: { username: string; email?: string; } | null;
  onLogout?: () => void;
}

const NAV_LINKS = [
  { to: "/", label: "Dashboard", end: true },
  { to: "/students", label: "Students" },
  { to: "/teachers", label: "Teachers" },
  { to: "/attendance", label: "Attendance" },
  { to: "/books", label: "Books" },
  { to: "/fees", label: "Fees" },
  { to: "/reports", label: "Reports" },
];

export default function Header({ admin, onLogout }: HeaderProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  // Close the profile menu on outside click or Escape
  useEffect(() => {
    if (!menuOpen) return;
    const onClick = (e: MouseEvent) => {
      if (!menuRef.current?.contains(e.target as Node)) setMenuOpen(false);
    };
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setMenuOpen(false);
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [menuOpen]);

  return (
    <header className="sticky top-0 z-40 w-full px-3 py-3.5 flex items-center justify-between bg-linear-to-b from-bg-main from-40% to-100% to-transparent">
      <div className="flex items-center space-x-8 min-w-0">
        <NavLink to="/" className="flex items-center space-x-2.5 bg-bg-card shrink-0 rounded-full p-1 shadow-md">
          <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center text-text-inverse shadow-sm">
            <School className="w-4 h-4" />
          </div>
          <span className="font-semibold text-md text-text-main tracking-tight mr-3">
            School Manager
          </span>
        </NavLink>

        <nav className="flex items-center space-x-1 bg-bg-card rounded-full p-1 shadow-md" aria-label="School sections">
          {NAV_LINKS.map(({ to, label, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `px-3 py-2 text-sm font-medium rounded-full transition-all ${
                  isActive
                    ? "bg-primary text-text-inverse shadow-sm"
                    : "text-text-main hover:bg-bg-muted"
                }`
              }
            >
              {label}
            </NavLink>
          ))}
        </nav>
      </div>

      <div className="flex items-center space-x-3">
        <button
          type="button"
          className="rounded-full btn bg-bg-card hover:bg-bg-muted shadow-md text-sm p-1"
          onClick={() => window.location.reload()}
        >
          <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center text-text-inverse shadow-sm">
            <RefreshCcw className="w-4 h-4" />
          </div>
        </button>
        <button
          type="button"
          className="rounded-full btn bg-bg-card hover:bg-bg-muted shadow-md ps-1 pe-3 py-1 text-sm"
          onClick={() => window.location.reload()}
        >
          <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center text-text-inverse shadow-sm">
            <SparklesIcon className="h-4 w-4 text-text-inverse" />
          </div> Voice Assistant
        </button>
        <div className="relative" ref={menuRef}>
          <button
            type="button"
            onClick={() => setMenuOpen((o) => !o)}
            aria-haspopup="menu"
            aria-expanded={menuOpen}
            className="flex items-center space-x-3 pl-1 py-1 pr-3 rounded-full shadow-md bg-bg-card hover:border-border-focus transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-border-focus"
          >
            <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center text-text-inverse">
              <User className="w-4 h-4" />
            </div>
            <div className="hidden sm:flex flex-col text-left">
              <span className="text-xs font-semibold text-text-main leading-tight">
                {admin?.username ?? "Guest"}
              </span>
              <span className="text-[10px] text-text-muted leading-tight">
                {admin?.email ?? "Administrator"}
              </span>
            </div>
            <ChevronDown
              className={`w-3.5 h-3.5 text-text-muted ml-1 transition-transform ${
                menuOpen ? "rotate-180" : ""
              }`}
            />
          </button>

          {menuOpen && (
            <div
              role="menu"
              className="absolute right-0 mt-2 w-48 rounded-xl border border-border-color bg-bg-card p-1.5 shadow-lg"
            >
              <div className="px-3 py-2 border-b border-border-color mb-1">
                <p className="text-xs font-semibold text-text-main truncate">
                  {admin?.username ?? "Guest"}
                </p>
                <p className="text-[10px] text-text-muted">{"School Admin"}</p>
              </div>
              {onLogout && <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setMenuOpen(false);
                  onLogout?.();
                }}
                disabled={!onLogout}
                className="w-full flex items-center gap-2 px-3 py-2 rounded-full text-sm text-text-main hover:bg-bg-muted transition-colors disabled:opacity-50"
              >
                <LogOut className="w-4 h-4" />
                Sign out
              </button>}
            </div>
          )}
        </div>
      </div>
    </header>
  );
}


