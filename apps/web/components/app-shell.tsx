"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  CalendarDays,
  ChevronDown,
  Clapperboard,
  Film,
  FolderOpen,
  Gauge,
  Menu,
  Moon,
  Settings2,
  Sparkles,
  Sun,
  X,
} from "lucide-react";
import { apiRequest } from "@/lib/api";

const links = [
  { href: "/", label: "Overview", icon: Gauge },
  { href: "/create", label: "Shorts studio", icon: Clapperboard },
  { href: "/agents", label: "AI agents", icon: Sparkles },
  { href: "/calendar", label: "Content calendar", icon: CalendarDays },
  { href: "/jobs", label: "My library", icon: FolderOpen },
  { href: "/settings", label: "Settings", icon: Settings2 },
];

type User = { username: string };
type SystemCheck = {
  checks?: {
    storage?: { bytes?: number; objects?: number };
    disk?: { used_bytes?: number; total_bytes?: number };
  };
};

function bytesLabel(bytes = 0): string {
  if (bytes < 1024 ** 2) return `${Math.round(bytes / 1024)} KB`;
  if (bytes < 1024 ** 3) return `${(bytes / 1024 ** 2).toFixed(1)} MB`;
  return `${(bytes / 1024 ** 3).toFixed(2)} GB`;
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [mobileNav, setMobileNav] = useState(false);
  const [system, setSystem] = useState<SystemCheck | null>(null);

  useEffect(() => {
    const saved = window.localStorage.getItem("clipforge-theme");
    const next = saved === "light" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    window.requestAnimationFrame(() => setTheme(next));
    apiRequest<User>("/auth/me")
      .then(setUser)
      .catch((error: { status?: number }) => {
        if (error.status === 401) router.replace("/login");
      });
    apiRequest<SystemCheck>("/system/check")
      .then(setSystem)
      .catch(() => undefined);
  }, [router]);

  const toggleTheme = () => {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    document.documentElement.dataset.theme = next;
    window.localStorage.setItem("clipforge-theme", next);
  };

  const logout = async () => {
    await apiRequest<void>("/auth/logout", { method: "POST" });
    router.replace("/login");
  };

  return (
    <div className="cf-root min-h-screen">
      <aside className="cf-sidebar fixed inset-y-0 left-0 z-30 hidden w-[248px] flex-col border-r px-4 py-6 lg:flex">
        <Link href="/" className="flex items-center gap-2.5 px-2">
          <span className="cf-brand-icon">
            <Film size={18} strokeWidth={2.5} />
          </span>
          <span className="text-[15px] font-semibold tracking-[-0.04em]">
            clipforge<span className="text-[var(--accent)]">.</span>
          </span>
        </Link>
        <Link
          href="/create"
          className="cf-primary mt-9 flex items-center justify-center gap-2 rounded-xl px-4 py-3 text-sm font-semibold"
        >
          <span aria-hidden>＋</span>Create new clips
        </Link>
        <div className="mt-9 space-y-1">
          <p className="cf-eyebrow px-3 pb-2">WORKSPACE</p>
          {links.map(({ href, label, icon: Icon }) => {
            const active =
              href === "/" ? path === "/" : path === href || path.startsWith(`${href}/`);
            return (
              <Link
                key={href}
                href={href}
                className={`cf-nav-link ${active ? "cf-nav-active" : ""}`}
              >
                <Icon size={17} strokeWidth={1.8} />
                {label}
                {label === "Shorts studio" && <span className="cf-nav-badge">NEW</span>}
              </Link>
            );
          })}
        </div>
        <div className="cf-card mt-auto rounded-xl p-3.5">
          <div className="flex items-center justify-between text-xs">
            <span className="cf-muted">Object storage</span>
            <span className="cf-subtle">{bytesLabel(system?.checks?.storage?.bytes ?? 0)}</span>
          </div>
          <div className="cf-meter mt-3">
            <span
              style={{
                width: `${system?.checks?.disk?.total_bytes ? Math.min(100, Math.round(((system.checks.disk.used_bytes ?? 0) / system.checks.disk.total_bytes) * 100)) : 0}%`,
              }}
            />
          </div>
          <p className="cf-subtle mt-2 text-[10px]">
            {system?.checks?.storage?.objects ?? 0} files · worker disk usage
          </p>
        </div>
        <button
          onClick={() => void logout()}
          className="cf-user mt-4 flex items-center gap-3 rounded-xl p-2 text-left"
        >
          <span className="cf-avatar">{user?.username?.slice(0, 2).toUpperCase() ?? "CF"}</span>
          <span className="min-w-0 flex-1">
            <span className="block truncate text-xs font-medium">
              {user?.username ?? "Local creator"}
            </span>
            <span className="cf-subtle mt-0.5 block text-[10px]">Local workspace · Sign out</span>
          </span>
          <ChevronDown size={14} className="cf-subtle" />
        </button>
      </aside>

      <div className="min-h-screen lg:pl-[248px]">
        <header className="cf-topbar sticky top-0 z-20 flex h-[68px] items-center justify-between border-b px-5 backdrop-blur-xl md:px-9">
          <div className="hidden items-center gap-2 text-xs lg:flex">
            <span className="cf-subtle">Workspace</span>
            <span className="cf-subtle">/</span>
            <span className="cf-muted">
              {links.find((link) => link.href === path)?.label ?? "Project"}
            </span>
          </div>
          <button
            className="flex items-center gap-2 lg:hidden"
            onClick={() => setMobileNav(!mobileNav)}
            aria-label={mobileNav ? "Close navigation" : "Open navigation"}
          >
            <span className="cf-brand-icon size-8">
              <Film size={16} />
            </span>
            <span className="text-sm font-semibold">
              clipforge<span className="text-[var(--accent)]">.</span>
            </span>
            {mobileNav ? <X size={18} /> : <Menu size={18} />}
          </button>
          <div className="flex items-center gap-2.5">
            <button
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
              className="cf-icon-button"
            >
              {theme === "dark" ? <Sun size={17} /> : <Moon size={17} />}
            </button>
            <span className="cf-avatar size-8 text-[10px] lg:hidden">
              {user?.username?.slice(0, 2).toUpperCase() ?? "CF"}
            </span>
          </div>
        </header>
        {mobileNav && (
          <nav className="cf-mobile-nav fixed inset-x-0 top-[68px] z-30 border-b p-3 lg:hidden">
            {links.map(({ href, label, icon: Icon }) => (
              <Link
                onClick={() => setMobileNav(false)}
                key={href}
                href={href}
                className="cf-nav-link"
              >
                <Icon size={17} />
                {label}
              </Link>
            ))}
            <button onClick={() => void logout()} className="cf-nav-link">
              Sign out
            </button>
          </nav>
        )}
        <main className="mx-auto max-w-[1280px] px-5 py-8 md:px-9 md:py-10">{children}</main>
      </div>
    </div>
  );
}
