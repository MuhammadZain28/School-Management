import { useEffect, useRef, useState } from "react";
import { NavLink } from "react-router-dom";
import { ChevronDown, User, LogOut, School, Mic, RefreshCcw } from "lucide-react";
import { useVoiceAssistant } from "../../features/voice/VoiceContext";

interface HeaderProps {
  admin?: { username: string; email?: string } | null;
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
  const { drawerOpen, setDrawerOpen, voiceState } = useVoiceAssistant();
  const isListening = voiceState === "listening";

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
    <header className="no-print sticky top-0 z-40 flex w-full items-center justify-between bg-linear-to-b from-bg-main from-40% to-transparent px-3 py-3.5">
      <div className="flex min-w-0 items-center space-x-6">
        <NavLink
          to="/"
          className="flex shrink-0 items-center space-x-2.5 rounded-full bg-bg-card p-1 shadow-md"
        >
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary text-text-inverse shadow-sm">
            <School className="h-4 w-4" />
          </div>
          <span className="me-3 text-md font-semibold tracking-tight text-text-main">
            School Manager
          </span>
        </NavLink>

        <nav
          className="flex items-center space-x-1 rounded-full bg-bg-card p-1 shadow-md"
          aria-label="School sections"
        >
          {NAV_LINKS.map(({ to, label, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `rounded-full px-3 py-2 text-sm font-medium transition-all ${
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
          className="btn rounded-full bg-bg-card p-1 text-sm shadow-md hover:bg-bg-muted"
          onClick={() => window.location.reload()}
          aria-label="Refresh page"
          title="Refresh"
        >
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary text-text-inverse shadow-sm">
            <RefreshCcw className="h-4 w-4" />
          </div>
        </button>
        <button
          type="button"
          className={`btn rounded-full ps-1 pe-3 py-1 text-sm shadow-md ${
            drawerOpen ? "bg-primary-light text-primary ring-2 ring-primary" : "bg-bg-card hover:bg-bg-muted"
          }`}
          onClick={() => setDrawerOpen((open) => !open)}
          aria-expanded={drawerOpen}
          aria-label="Toggle Voice Assistant"
        >
          <div
            className={`flex h-8 w-8 items-center justify-center rounded-full text-text-inverse shadow-sm ${
              isListening ? "animate-pulse bg-danger" : "bg-primary"
            }`}
          >
            <Mic className="h-4 w-4 text-text-inverse" />
          </div>
          <span>{isListening ? "Listening..." : "Voice Assistant"}</span>
        </button>
        <div className="relative" ref={menuRef}>
          <button
            type="button"
            onClick={() => setMenuOpen((o) => !o)}
            aria-haspopup="menu"
            aria-expanded={menuOpen}
            className="flex items-center space-x-3 rounded-full bg-bg-card py-1 ps-1 pe-3 shadow-md transition-all hover:border-border-focus focus:outline-none focus-visible:ring-2 focus-visible:ring-border-focus"
          >
            <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary text-text-inverse">
              <User className="h-4 w-4" />
            </div>
            <div className="flex flex-col text-left">
              <span className="text-xs font-semibold leading-tight text-text-main">
                {admin?.username ?? "Guest"}
              </span>
              <span className="text-[10px] leading-tight text-text-muted">
                {admin?.email ?? "Administrator"}
              </span>
            </div>
            <ChevronDown
              className={`ms-1 h-3.5 w-3.5 text-text-muted transition-transform ${
                menuOpen ? "rotate-180" : ""
              }`}
            />
          </button>

          {menuOpen && (
            <div
              role="menu"
              className="absolute right-0 mt-2 w-48 rounded-xl border border-border-color bg-bg-card p-1.5 shadow-lg"
            >
              <div className="mb-1 border-b border-border-color px-3 py-2">
                <p className="truncate text-xs font-semibold text-text-main">
                  {admin?.username ?? "Guest"}
                </p>
                <p className="text-[10px] text-text-muted">School Admin</p>
              </div>
              {onLogout && (
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setMenuOpen(false);
                    onLogout();
                  }}
                  className="flex w-full items-center gap-2 rounded-full px-3 py-2 text-sm text-text-main transition-colors hover:bg-bg-muted"
                >
                  <LogOut className="h-4 w-4" />
                  Sign out
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
