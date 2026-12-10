// components/Sidebar.tsx
import { NavLink } from "react-router-dom";
import {
  LayoutDashboard,
  Users,
  UserRound,
  CalendarCheck,
  BookOpen,
  CalendarDays,
  Shapes,
  CircleDollarSign,
  FileText,
  Settings,
  Sun,
  Moon,
  type LucideIcon,
} from "lucide-react";

type NavEntry = { to: string; label: string; icon: LucideIcon };

const NAV_ITEMS: NavEntry[] = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/students", label: "Students", icon: Users },
  { to: "/teachers", label: "Teachers", icon: UserRound },
  { to: "/attendance", label: "Attendance", icon: CalendarCheck },
  { to: "/books", label: "Books & packages", icon: BookOpen },
  { to: "/academic-years", label: "Academic years", icon: CalendarDays },
  { to: "/classes", label: "Classes", icon: Shapes },
  { to: "/fees", label: "Fees & invoices", icon: CircleDollarSign },
  { to: "/reports", label: "Reports", icon: FileText },
  { to: "/settings", label: "Settings & backup", icon: Settings },
];

interface SidebarProps {
  admin?: { username: string; } | null;
  resolvedTheme: "light" | "dark";
  toggleTheme: () => void;
}

/** Tooltip shown to the right of an icon on hover/focus */
function Tip({ children }: { children: React.ReactNode }) {
  return (
    <span
      role="tooltip"
      className="pointer-events-none absolute left-full top-1/2 z-50 ml-3 -translate-y-1/2 whitespace-nowrap rounded-full bg-black px-2.5 py-1.5 text-xs font-medium text-white opacity-0 shadow-lg transition-opacity duration-150 group-hover:opacity-100 group-focus-visible:opacity-100"
    >
      {children}
    </span>
  );
}

const baseBtn =
  "group relative flex h-10 w-10 items-center justify-center rounded-full transition-colors duration-150 focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-border-focus)]";
const idleBtn =
  "text-text-main hover:bg-bg-muted hover:text-text-main";
const activeBtn =
  "bg-primary text-text-inverse shadow-md";

export default function Sidebar({
  admin,
  resolvedTheme,
  toggleTheme,
}: SidebarProps) {
  const isDark = resolvedTheme === "dark";

  return (
    <aside
      aria-label="Primary"
      className="sticky top-16 flex w-17 flex-col items-center gap-4 justify-between py-1 z-50 h-0"
    >
      {/* Top: logo + theme switch */}
      <div className="flex flex-col items-center gap-4">
        <div className="flex flex-col items-center gap-1 bg-bg-card rounded-full p-1 shadow-md">
          <button
            type="button"
            onClick={() => isDark && toggleTheme()}
            aria-label="Light mode"
            aria-pressed={!isDark}
            className={`${baseBtn} h-8 w-8 ${!isDark ? "bg-primary text-text-inverse" : idleBtn}`}
          >
            <Sun size={16} />
            <Tip>Light mode</Tip>
          </button>
          <button
            type="button"
            onClick={() => !isDark && toggleTheme()}
            aria-label="Dark mode"
            aria-pressed={isDark}
            className={`${baseBtn} h-8 w-8 ${isDark ? "bg-primary text-text-inverse" : idleBtn}`}
          >
            <Moon size={16} />
            <Tip>Dark mode</Tip>
          </button>
        </div>
      </div>

      {/* Middle: navigation */}
      <nav className="flex flex-col items-center gap-2 py-2 bg-bg-card rounded-full p-1 shadow-md">
        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/"}
            aria-label={label}
            className={({ isActive }) =>
              `${baseBtn} ${isActive ? activeBtn : idleBtn}`
            }
          >
            <Icon size={18} />
            <Tip>{label}</Tip>
          </NavLink>
        ))}
      </nav>

      {/* Bottom: user + sign out */}
      {admin && (
        <div className="flex flex-col items-center gap-2 bg-bg-card rounded-full p-1 shadow-md">
          <div
            className="group relative flex h-9 w-9 items-center justify-center rounded-full bg-primary text-text-inverse text-sm font-semibold uppercase"
            aria-label={`${admin.username}, Administrator`}
          >
            {admin.username.charAt(0)}
            <Tip>
              {admin.username} | {"School Admin"}
            </Tip>
          </div>
        </div>
      )}
    </aside>
  );
}









