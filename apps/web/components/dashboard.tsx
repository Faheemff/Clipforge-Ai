"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  ArrowUpRight,
  Clapperboard,
  Clock3,
  Film,
  LoaderCircle,
  Play,
  Plus,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { ApiError, apiRequest, formatDuration, readableError } from "@/lib/api";

type Job = {
  id: string;
  title: string | null;
  channel: string | null;
  duration_seconds: number | null;
  status: string;
  progress: number;
  error_message: string | null;
  created_at: string;
};

const statusLabel: Record<string, string> = {
  queued: "Queued",
  metadata: "Checking source",
  downloading: "Downloading",
  transcribing: "Transcribing",
  transcribed: "Transcribed",
  analyzing: "Finding moments",
  suggestions: "Ready to review",
  rendering: "Rendering",
  ready: "Ready",
  failed: "Needs attention",
  cancelled: "Cancelled",
};

export function Dashboard() {
  const router = useRouter();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [sourceUrl, setSourceUrl] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [weekCount, setWeekCount] = useState(0);

  useEffect(() => {
    apiRequest<Job[]>("/jobs")
      .then(setJobs)
      .catch((reason: unknown) => {
        if (reason instanceof ApiError && reason.status !== 401) setError(readableError(reason));
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      const cutoff = Date.now() - 7 * 24 * 60 * 60 * 1000;
      setWeekCount(jobs.filter((job) => new Date(job.created_at).getTime() >= cutoff).length);
    }, 0);
    return () => window.clearTimeout(timer);
  }, [jobs]);

  const begin = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError("");
    if (!sourceUrl.trim()) {
      setError("Paste a YouTube link to get started.");
      return;
    }
    router.push(`/create?url=${encodeURIComponent(sourceUrl.trim())}`);
  };

  const activeCount = jobs.filter(
    (job) => !["ready", "failed", "cancelled"].includes(job.status),
  ).length;
  const readyCount = jobs.filter((job) => job.status === "ready").length;
  const today = new Intl.DateTimeFormat(undefined, {
    weekday: "long",
    month: "long",
    day: "numeric",
  }).format(new Date());

  return (
    <AppShell>
      <div className="flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
        <div>
          <p className="cf-muted text-xs">{today}</p>
          <h1 className="mt-2 text-[30px] font-medium tracking-[-.045em] md:text-[36px]">
            Your studio, at a glance <span className="text-[var(--accent)]">✳</span>
          </h1>
          <p className="cf-muted mt-2 text-[13px]">
            Make a little more from the videos you’ve already made.
          </p>
        </div>
        <Link
          href="/create"
          className="cf-secondary flex w-fit items-center gap-2 rounded-lg px-3.5 py-2.5 text-xs"
        >
          <Plus size={15} />
          New project
        </Link>
      </div>

      <div className="mt-8 grid gap-4 xl:grid-cols-[1.45fr_.85fr]">
        <div className="cf-card-raised relative overflow-hidden rounded-2xl p-6 md:p-8">
          <div className="pointer-events-none absolute -right-10 -top-16 size-64 rounded-full border border-[var(--accent)]/10" />
          <div className="pointer-events-none absolute -right-1 -top-7 size-44 rounded-full border border-[var(--accent)]/10" />
          <div className="relative max-w-[570px]">
            <span className="cf-tag inline-flex items-center gap-1.5 border-[var(--accent)]/20 text-[var(--accent)]">
              <Sparkles size={12} />
              YOUR CREATIVE STUDIO
            </span>
            <h2 className="mt-5 text-[25px] font-medium leading-[1.2] tracking-[-.04em] md:text-[30px]">
              One great video.
              <br />A week of <span className="text-[var(--accent)]">possibilities.</span>
            </h2>
            <p className="cf-muted mt-3 max-w-[370px] text-xs leading-5">
              Find the moments people will remember. Your next set of shorts starts with a link.
            </p>
            <form
              onSubmit={begin}
              className="mt-6 flex max-w-[580px] flex-col gap-2 rounded-xl border border-[var(--border-strong)] bg-[var(--background)]/70 p-1.5 sm:flex-row"
            >
              <label className="flex min-w-0 flex-1 items-center gap-2 px-2.5">
                <span className="grid size-7 shrink-0 place-items-center rounded-md bg-[var(--surface-raised)]">
                  <ArrowRight className="rotate-[-45deg] text-[var(--muted)]" size={14} />
                </span>
                <span className="sr-only">YouTube video link</span>
                <input
                  value={sourceUrl}
                  onChange={(event) => setSourceUrl(event.target.value)}
                  className="min-w-0 flex-1 bg-transparent text-[11px] outline-none placeholder:text-[var(--subtle)]"
                  placeholder="Paste a YouTube video link..."
                />
              </label>
              <button className="cf-primary flex shrink-0 items-center justify-center gap-2 rounded-lg px-4 py-2.5 text-[11px] font-semibold">
                Find my clips <ArrowUpRight size={14} />
              </button>
            </form>
            {error && (
              <p role="alert" className="mt-2 text-xs text-red-500">
                {error}
              </p>
            )}
            <p className="cf-subtle mt-3 text-[10px]">
              You’ll review every moment before a final clip is rendered.
            </p>
          </div>
        </div>
        <div className="cf-card flex flex-col justify-between rounded-2xl p-6">
          <div>
            <div className="flex items-center justify-between">
              <span className="cf-eyebrow">YOUR WORKSPACE</span>
              <span className="cf-tag">LAST 7 DAYS</span>
            </div>
            <div className="mt-7 grid grid-cols-3 gap-3">
              <div>
                <p className="text-[25px] font-medium tracking-[-.05em]">{jobs.length}</p>
                <p className="cf-muted mt-1 text-[10px]">projects</p>
              </div>
              <div>
                <p className="text-[25px] font-medium tracking-[-.05em]">{activeCount}</p>
                <p className="cf-muted mt-1 text-[10px]">in progress</p>
              </div>
              <div>
                <p className="text-[25px] font-medium tracking-[-.05em]">{readyCount}</p>
                <p className="cf-muted mt-1 text-[10px]">ready</p>
              </div>
            </div>
          </div>
          <div className="mt-8 flex items-center justify-between border-t border-[var(--border)] pt-4">
            <div>
              <p className="text-xs font-medium">
                {weekCount} {weekCount === 1 ? "project" : "projects"} started this week
              </p>
              <p className="cf-muted mt-1 text-[10px]">Every small step counts.</p>
            </div>
            <div className="grid size-10 place-items-center rounded-xl bg-[color-mix(in_srgb,var(--accent)_14%,transparent)] text-[var(--accent)]">
              <Clapperboard size={18} />
            </div>
          </div>
        </div>
      </div>

      <div className="mt-11 flex items-end justify-between">
        <div>
          <h2 className="text-[17px] font-medium tracking-[-.03em]">Recent projects</h2>
          <p className="cf-muted mt-1 text-[11px]">Pick up where you left off.</p>
        </div>
        <Link className="cf-muted text-[11px] transition hover:text-[var(--accent)]" href="/jobs">
          View all <ArrowUpRight className="ml-1 inline" size={13} />
        </Link>
      </div>
      <section className="cf-card mt-4 overflow-hidden rounded-xl" aria-label="Recent projects">
        <div className="cf-eyebrow hidden grid-cols-[minmax(220px,1.8fr)_1fr_.8fr_1fr] gap-4 border-b border-[var(--border)] px-5 py-3 md:grid">
          <span>PROJECT</span>
          <span>CREATED</span>
          <span>DURATION</span>
          <span>STATUS</span>
        </div>
        {loading ? (
          <div className="cf-muted flex items-center gap-2 p-6 text-xs">
            <LoaderCircle className="animate-spin" size={15} />
            Loading projects…
          </div>
        ) : jobs.length === 0 ? (
          <div className="p-8 text-center">
            <div className="mx-auto grid size-11 place-items-center rounded-xl bg-[var(--surface-raised)] text-[var(--accent)]">
              <Film size={20} />
            </div>
            <h3 className="mt-4 text-sm font-medium">Your next project starts with a link</h3>
            <p className="cf-muted mx-auto mt-1 max-w-sm text-xs leading-5">
              Paste a video URL above. ClipForge will show you suggestions before it renders
              anything.
            </p>
            <Link
              href="/create"
              className="cf-primary mt-4 inline-flex items-center gap-2 rounded-lg px-3.5 py-2.5 text-xs font-semibold"
            >
              Start with a video <ArrowRight size={14} />
            </Link>
          </div>
        ) : (
          jobs.slice(0, 8).map((job, index) => (
            <article
              key={job.id}
              className={`grid grid-cols-[minmax(0,1fr)_auto] items-center gap-4 px-4 py-4 md:grid-cols-[minmax(220px,1.8fr)_1fr_.8fr_1fr] md:px-5 ${index < Math.min(jobs.length, 8) - 1 ? "border-b border-[var(--border)]" : ""}`}
            >
              <Link href={`/jobs/${job.id}`} className="flex min-w-0 items-center gap-3">
                <span className="grid size-[42px] shrink-0 place-items-center rounded-lg bg-[var(--surface-raised)] text-[var(--accent)]">
                  <Film size={17} />
                </span>
                <span className="min-w-0">
                  <span className="block truncate text-xs font-medium">
                    {job.title ?? "YouTube video"}
                  </span>
                  <span className="cf-muted mt-1 block truncate text-[10px]">
                    {job.channel ?? "Unknown channel"}
                  </span>
                </span>
              </Link>
              <span className="cf-muted hidden text-[11px] md:block">
                {new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" }).format(
                  new Date(job.created_at),
                )}
              </span>
              <span className="cf-muted hidden text-[11px] md:block">
                {formatDuration(job.duration_seconds)}
              </span>
              <div className="flex items-center justify-end gap-2">
                <span
                  className={`size-1.5 rounded-full ${job.status === "ready" || job.status === "suggestions" ? "bg-[var(--accent)]" : job.status === "failed" ? "bg-red-500" : "bg-sky-400"}`}
                />
                <span className="cf-muted text-[10px]">
                  {statusLabel[job.status] ?? job.status}
                </span>
                <Link
                  href={`/jobs/${job.id}`}
                  aria-label={`Open ${job.title ?? "project"}`}
                  className="cf-subtle ml-1 rounded p-1 hover:text-[var(--foreground)]"
                >
                  <ArrowUpRight size={14} />
                </Link>
              </div>
            </article>
          ))
        )}
      </section>

      <section className="mt-11">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-[17px] font-medium tracking-[-.03em]">Your creative team</h2>
              <span className="cf-tag border-[var(--accent)]/20 text-[var(--accent)]">
                AI AGENTS
              </span>
            </div>
            <p className="cf-muted mt-1 text-[11px]">A little help with the bigger picture.</p>
          </div>
          <Link className="cf-muted text-[11px] hover:text-[var(--accent)]" href="/agents">
            Meet all agents <ArrowUpRight className="ml-1 inline" size={13} />
          </Link>
        </div>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {[
            {
              title: "Channel strategist",
              text: "Build your bigger picture",
              tag: "ROADMAP",
              icon: Sparkles,
            },
            {
              title: "Today's planner",
              text: "Your next post, figured out",
              tag: "DAILY",
              icon: Clock3,
            },
            {
              title: "Story & script",
              text: "Turn an idea into a story",
              tag: "CREATE",
              icon: Play,
            },
            {
              title: "SEO studio",
              text: "Find the right words",
              tag: "OPTIMIZE",
              icon: ArrowRight,
            },
          ].map(({ title, text, tag, icon: Icon }) => (
            <Link
              key={title}
              href={`/agents?agent=${encodeURIComponent(title)}`}
              className="cf-card group rounded-xl p-4 transition hover:border-[var(--accent)]/35"
            >
              <div className="flex items-start justify-between">
                <span className="grid size-8 place-items-center rounded-lg bg-[var(--surface-raised)] text-[var(--accent)]">
                  <Icon size={16} />
                </span>
                <span className="cf-subtle text-[9px] tracking-[.12em]">{tag}</span>
              </div>
              <p className="mt-4 text-xs font-medium">{title}</p>
              <div className="mt-1 flex items-center justify-between">
                <p className="cf-muted text-[10px]">{text}</p>
                <ArrowUpRight size={13} className="cf-subtle group-hover:text-[var(--accent)]" />
              </div>
            </Link>
          ))}
        </div>
      </section>

      <footer className="cf-muted mt-12 flex flex-col gap-2 border-t border-[var(--border)] pt-5 text-[10px] leading-5 sm:flex-row sm:items-center sm:justify-between">
        <span>ClipForge AI · Your creative work, in good hands.</span>
        <span className="flex items-start gap-1.5 sm:max-w-[60%] sm:justify-end">
          <ShieldAlert className="mt-0.5 shrink-0" size={12} />
          Only process videos you own or have permission to use. Follow copyright law and YouTube
          Terms of Service.
        </span>
      </footer>
    </AppShell>
  );
}
