"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowUpRight,
  CircleAlert,
  Clock3,
  Film,
  LoaderCircle,
  Plus,
  RefreshCw,
  Trash2,
  X,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { apiRequest, formatDuration, readableError } from "@/lib/api";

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

const names: Record<string, string> = {
  queued: "Queued",
  metadata: "Checking source",
  downloading: "Downloading",
  transcribing: "Transcribing",
  transcribed: "Transcribed",
  analyzing: "Finding moments",
  suggestions: "Ready to review",
  rendering: "Rendering",
  ready: "Ready",
  expired: "Files expired",
  failed: "Needs attention",
  cancelled: "Cancelled",
};

export default function JobsPage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      setJobs(await apiRequest<Job[]>("/jobs"));
      setError("");
    } catch (reason) {
      setError(readableError(reason));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const initialTimer = window.setTimeout(() => void refresh(), 0);
    const timer = window.setInterval(() => void refresh(), 5000);
    return () => {
      window.clearTimeout(initialTimer);
      window.clearInterval(timer);
    };
  }, [refresh]);

  const runAction = async (jobId: string, action: "retry" | "cancel" | "delete") => {
    if (
      action === "delete" &&
      !window.confirm("Delete this project and its stored clips? This cannot be undone.")
    )
      return;
    try {
      await apiRequest(`/jobs/${jobId}/${action}`, {
        method: action === "delete" ? "DELETE" : "POST",
      });
      await refresh();
    } catch (reason) {
      setError(readableError(reason));
    }
  };

  return (
    <AppShell>
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="cf-eyebrow">YOUR LIBRARY</p>
          <h1 className="mt-2 text-[28px] font-medium tracking-[-.04em]">Projects</h1>
          <p className="cf-muted mt-1 text-xs">
            Track analysis, review moments, and download finished clips.
          </p>
        </div>
        <Link
          href="/create"
          className="cf-primary flex w-fit items-center gap-2 rounded-lg px-3.5 py-2.5 text-xs font-semibold"
        >
          <Plus size={14} />
          New project
        </Link>
      </div>
      {error && (
        <p role="alert" className="cf-alert mt-5 flex items-center gap-2 text-xs text-red-500">
          <CircleAlert size={15} />
          {error}
        </p>
      )}
      <section className="mt-6 space-y-3" aria-label="All video projects">
        {loading ? (
          <div className="cf-card flex items-center gap-2 rounded-xl p-6 text-xs">
            <LoaderCircle size={15} className="animate-spin" />
            Loading your library…
          </div>
        ) : jobs.length === 0 ? (
          <div className="cf-card rounded-2xl p-10 text-center">
            <Film className="mx-auto text-[var(--accent)]" size={25} />
            <h2 className="mt-4 text-sm font-medium">No projects yet</h2>
            <p className="cf-muted mt-1 text-xs">
              Add a YouTube video to begin your first set of clip suggestions.
            </p>
            <Link
              href="/create"
              className="cf-primary mt-4 inline-flex items-center gap-2 rounded-lg px-3.5 py-2.5 text-xs font-semibold"
            >
              <Plus size={14} />
              Start a project
            </Link>
          </div>
        ) : (
          jobs.map((job) => (
            <article key={job.id} className="cf-card rounded-xl p-4 md:p-5">
              <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                <Link href={`/jobs/${job.id}`} className="flex min-w-0 items-center gap-3">
                  <span className="grid size-10 shrink-0 place-items-center rounded-lg bg-[var(--surface-raised)] text-[var(--accent)]">
                    <Film size={17} />
                  </span>
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-medium">
                      {job.title ?? "YouTube video"}
                    </span>
                    <span className="cf-muted mt-1 block truncate text-[10px]">
                      {job.channel ?? "Unknown channel"} · {formatDuration(job.duration_seconds)} ·{" "}
                      {new Date(job.created_at).toLocaleDateString()}
                    </span>
                  </span>
                </Link>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="cf-tag flex items-center gap-1.5">
                    <span
                      className={`size-1.5 rounded-full ${job.status === "failed" ? "bg-red-500" : job.status === "ready" || job.status === "suggestions" ? "bg-[var(--accent)]" : "bg-sky-400"}`}
                    />
                    {names[job.status] ?? job.status}
                  </span>
                  <span className="cf-muted flex items-center gap-1 text-[10px]">
                    <Clock3 size={12} />
                    {job.progress}%
                  </span>
                  <Link
                    href={`/jobs/${job.id}`}
                    className="cf-secondary rounded-lg p-2"
                    aria-label={`Open ${job.title ?? "project"}`}
                  >
                    <ArrowUpRight size={14} />
                  </Link>
                  {job.status === "failed" && (
                    <button
                      onClick={() => void runAction(job.id, "retry")}
                      className="cf-secondary rounded-lg p-2"
                      aria-label="Retry job"
                    >
                      <RefreshCw size={14} />
                    </button>
                  )}
                  {!["ready", "failed", "cancelled"].includes(job.status) && (
                    <button
                      onClick={() => void runAction(job.id, "cancel")}
                      className="cf-secondary rounded-lg p-2"
                      aria-label="Cancel job"
                    >
                      <X size={14} />
                    </button>
                  )}
                  <button
                    onClick={() => void runAction(job.id, "delete")}
                    className="cf-secondary rounded-lg p-2 text-red-500"
                    aria-label="Delete project"
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              </div>
              <div className="cf-progress mt-4">
                <span style={{ width: `${Math.min(100, Math.max(0, job.progress))}%` }} />
              </div>
              {job.error_message && (
                <p className="mt-2 text-[10px] text-red-500">{job.error_message}</p>
              )}
            </article>
          ))
        )}
      </section>
    </AppShell>
  );
}
