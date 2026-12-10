"use client";

import { ChangeEvent, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  ArrowLeft,
  ArrowRight,
  Check,
  CircleAlert,
  Clock3,
  Download,
  LoaderCircle,
  Play,
  RefreshCw,
  Save,
  Sparkles,
  WandSparkles,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Slider } from "@/components/ui/slider";
import { API_BASE, apiRequest, formatDuration, formatTime, readableError } from "@/lib/api";

type Job = {
  id: string;
  title: string | null;
  channel: string | null;
  duration_seconds: number | null;
  options: Record<string, unknown>;
  status: string;
  progress: number;
  eta_seconds: number | null;
  error_code: string | null;
  error_message: string | null;
  created_at: string;
};
type Clip = {
  id: string;
  rank: number;
  start_seconds: number;
  end_seconds: number;
  source_start_seconds: number;
  source_end_seconds: number;
  score: number;
  reason: string;
  hook_line: string;
  topic: string;
  selected: boolean;
  preview_url: string | null;
  rendered_url: string | null;
  metadata_json: Record<string, unknown>;
};
type Event = {
  id: string;
  step: string;
  status: string;
  progress: number;
  message: string;
  created_at: string;
};
type WritableFile = { write(contents: Blob): Promise<void>; close(): Promise<void> };
type DirectoryHandle = {
  getFileHandle(
    name: string,
    options: { create: true },
  ): Promise<{ createWritable(): Promise<WritableFile> }>;
};
type FilePickerWindow = Window & {
  showDirectoryPicker?: (options?: { mode?: "readwrite" }) => Promise<DirectoryHandle>;
};

const activeStates = new Set([
  "queued",
  "metadata",
  "downloading",
  "transcribing",
  "transcribed",
  "analyzing",
  "retrying",
]);

export default function JobDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const [job, setJob] = useState<Job | null>(null);
  const [clips, setClips] = useState<Clip[]>([]);
  const [events, setEvents] = useState<Event[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [rendering, setRendering] = useState(false);
  const [savingFolder, setSavingFolder] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    try {
      const [nextJob, nextClips, nextEvents] = await Promise.all([
        apiRequest<Job>(`/jobs/${id}`),
        apiRequest<Clip[]>(`/jobs/${id}/clips`),
        apiRequest<Event[]>(`/jobs/${id}/events`),
      ]);
      setJob(nextJob);
      setClips(nextClips);
      setEvents(nextEvents);
      setError("");
    } catch (reason) {
      setError(readableError(reason));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    const initialTimer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(initialTimer);
  }, [load]);
  useEffect(() => {
    if (!job || !activeStates.has(job.status)) return;
    const timer = window.setInterval(() => void load(), 3000);
    return () => window.clearInterval(timer);
  }, [job, load]);

  const updateClip = (
    clipId: string,
    field: "start_seconds" | "end_seconds" | "selected",
    value: number | boolean,
  ) => {
    setClips((current) =>
      current.map((clip) => (clip.id === clipId ? { ...clip, [field]: value } : clip)),
    );
  };

  const save = async () => {
    setSaving(true);
    setError("");
    try {
      const saved = await apiRequest<Clip[]>(`/jobs/${id}/clips`, {
        method: "PATCH",
        body: JSON.stringify({
          clips: clips.map(({ id: clipId, start_seconds, end_seconds, selected }) => ({
            id: clipId,
            start_seconds,
            end_seconds,
            selected,
          })),
        }),
      });
      setClips(saved);
      setNotice("Your choices and sentence-aligned cut points are saved.");
      window.setTimeout(() => setNotice(""), 3500);
    } catch (reason) {
      setError(readableError(reason));
    } finally {
      setSaving(false);
    }
  };

  const generate = async () => {
    setRendering(true);
    setError("");
    try {
      await apiRequest(`/jobs/${id}/render`, { method: "POST" });
      await load();
      setNotice("Rendering has started.");
    } catch (reason) {
      setError(readableError(reason));
    } finally {
      setRendering(false);
    }
  };

  const retry = async () => {
    try {
      await apiRequest(`/jobs/${id}/retry`, { method: "POST" });
      await load();
    } catch (reason) {
      setError(readableError(reason));
    }
  };

  const cancel = async () => {
    try {
      await apiRequest(`/jobs/${id}/cancel`, { method: "POST" });
      await load();
    } catch (reason) {
      setError(readableError(reason));
    }
  };

  const saveToFolder = async () => {
    const picker = (window as FilePickerWindow).showDirectoryPicker;
    if (!picker) {
      const download = document.createElement("a");
      download.href = `${API_BASE}/api/v1/jobs/${id}/download.zip`;
      download.download = "clipforge-clips.zip";
      download.click();
      return;
    }
    setSavingFolder(true);
    setError("");
    try {
      const directory = await picker({ mode: "readwrite" });
      for (const clip of clips.filter((item) => item.rendered_url)) {
        const response = await fetch(`${API_BASE}/api/v1/clips/${clip.id}/download`, {
          credentials: "include",
        });
        if (!response.ok) throw new Error(`Clip ${clip.rank} could not be downloaded.`);
        const safeTopic =
          clip.topic
            .replace(/[^A-Za-z0-9_-]+/g, "-")
            .replace(/^-+|-+$/g, "")
            .slice(0, 40) || "clip";
        const file = await directory.getFileHandle(
          `clipforge-${safeTopic}-${String(clip.rank).padStart(2, "0")}.mp4`,
          { create: true },
        );
        const output = await file.createWritable();
        await output.write(await response.blob());
        await output.close();
      }
      setNotice("Your clips were saved to the selected folder.");
    } catch (reason) {
      if (reason instanceof DOMException && reason.name === "AbortError") return;
      setError(readableError(reason));
    } finally {
      setSavingFolder(false);
    }
  };

  const selectedCount = clips.filter((clip) => clip.selected).length;
  const title = job?.title ?? "Your video project";
  const stage =
    job?.status === "failed"
      ? "Needs attention"
      : job?.status === "suggestions"
        ? "Review your moments"
        : job?.status === "ready"
          ? "Your clips are ready"
          : job?.status === "rendering"
            ? "Rendering your clips"
            : "Finding the moments worth sharing";

  return (
    <AppShell>
      <Link
        href="/jobs"
        className="cf-muted inline-flex items-center gap-1.5 text-xs hover:text-[var(--foreground)]"
      >
        <ArrowLeft size={14} />
        All projects
      </Link>
      {loading ? (
        <div className="cf-card mt-6 flex items-center gap-2 rounded-2xl p-8 text-sm">
          <LoaderCircle className="animate-spin" size={17} />
          Loading project…
        </div>
      ) : !job ? (
        <div className="cf-alert mt-6 text-sm">{error || "This project could not be found."}</div>
      ) : (
        <>
          <div className="mt-5 flex flex-col justify-between gap-4 lg:flex-row lg:items-start">
            <div className="min-w-0">
              <p className="cf-eyebrow">VIDEO PROJECT · {formatDuration(job.duration_seconds)}</p>
              <h1 className="mt-2 line-clamp-2 text-[26px] font-medium tracking-[-.04em]">
                {title}
              </h1>
              <p className="cf-muted mt-1 text-xs">{job.channel ?? "YouTube video"}</p>
            </div>
            <div className="flex flex-wrap gap-2">
              {activeStates.has(job.status) && (
                <button
                  onClick={() => void cancel()}
                  className="cf-secondary rounded-lg px-3 py-2 text-xs"
                >
                  Cancel job
                </button>
              )}
              {job.status === "failed" && (
                <button
                  onClick={() => void retry()}
                  className="cf-secondary flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs"
                >
                  <RefreshCw size={13} />
                  Retry
                </button>
              )}
              {job.status === "ready" && (
                <>
                  <button
                    onClick={() => void saveToFolder()}
                    disabled={savingFolder}
                    className="cf-secondary flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs"
                  >
                    {savingFolder ? (
                      <LoaderCircle className="animate-spin" size={14} />
                    ) : (
                      <Download size={14} />
                    )}
                    {savingFolder ? "Saving…" : "Save to folder"}
                  </button>
                  <a
                    href={`${API_BASE}/api/v1/jobs/${id}/download.zip`}
                    className="cf-primary flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold"
                  >
                    <Download size={14} />
                    Download all ZIP
                  </a>
                </>
              )}
            </div>
          </div>

          <section className="cf-card mt-6 rounded-2xl p-5 md:p-6">
            <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
              <div>
                <div className="flex items-center gap-2">
                  <span className="grid size-8 place-items-center rounded-lg bg-[var(--surface-raised)] text-[var(--accent)]">
                    <WandSparkles size={16} />
                  </span>
                  <div>
                    <p className="text-sm font-medium">{stage}</p>
                    <p className="cf-muted mt-0.5 text-[10px]">
                      {job.status.replaceAll("_", " ")} · {job.progress}%
                    </p>
                  </div>
                </div>
                {job.status === "failed" && (
                  <p role="alert" className="mt-4 flex items-start gap-2 text-xs text-red-500">
                    <CircleAlert size={15} className="mt-0.5 shrink-0" />
                    {job.error_message}
                  </p>
                )}
                {notice && (
                  <p
                    role="status"
                    className="mt-3 flex items-center gap-2 text-xs text-[var(--accent)]"
                  >
                    <Check size={14} />
                    {notice}
                  </p>
                )}
                {error && (
                  <p role="alert" className="cf-muted mt-3 text-xs">
                    {error}
                  </p>
                )}
              </div>
              <div className="cf-tag flex w-fit items-center gap-1.5">
                <Clock3 size={12} />
                {job.eta_seconds
                  ? `~${Math.ceil(job.eta_seconds / 60)} min remaining`
                  : job.status === "suggestions"
                    ? "No final render started"
                    : "Working in the background"}
              </div>
            </div>
            <div className="cf-progress mt-5">
              <span style={{ width: `${Math.min(100, Math.max(0, job.progress))}%` }} />
            </div>
            <div className="cf-muted mt-2 flex justify-between text-[10px]">
              <span>Analysis and suggestions</span>
              <span>{job.progress}%</span>
            </div>
            {activeStates.has(job.status) && (
              <div className="cf-muted mt-5 flex items-center gap-2 text-xs">
                <LoaderCircle className="animate-spin" size={14} />
                Keep this page open to follow the job, or come back later.
              </div>
            )}
          </section>

          {job.status === "suggestions" && (
            <section className="mt-8">
              <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
                <div>
                  <p className="cf-eyebrow">SUGGESTIONS · {clips.length} FOUND</p>
                  <h2 className="mt-1 text-xl font-medium tracking-[-.03em]">
                    Choose your moments
                  </h2>
                  <p className="cf-muted mt-1 text-xs">
                    Preview each clip, adjust the handles, and select what you want rendered.
                  </p>
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={() => void save()}
                    disabled={saving || clips.length === 0}
                    className="cf-secondary flex items-center gap-1.5 rounded-lg px-3.5 py-2.5 text-xs"
                  >
                    {saving ? (
                      <LoaderCircle className="animate-spin" size={14} />
                    ) : (
                      <Save size={14} />
                    )}
                    Save choices
                  </button>
                  <button
                    onClick={() => void generate()}
                    disabled={rendering || selectedCount === 0}
                    className="cf-primary flex items-center gap-1.5 rounded-lg px-3.5 py-2.5 text-xs font-semibold"
                  >
                    {rendering ? (
                      <LoaderCircle className="animate-spin" size={14} />
                    ) : (
                      <ArrowRight size={14} />
                    )}
                    Generate {selectedCount} clips
                  </button>
                </div>
              </div>
              {clips.length === 0 ? (
                <div className="cf-card mt-4 rounded-xl p-8 text-center">
                  <Sparkles className="mx-auto text-[var(--accent)]" size={22} />
                  <h3 className="mt-3 text-sm font-medium">No clear clip suggestions found</h3>
                  <p className="cf-muted mt-1 text-xs">
                    Try another video or adjust your clip length and niche hint.
                  </p>
                </div>
              ) : (
                <div className="mt-4 grid gap-4 xl:grid-cols-2">
                  {clips.map((clip) => (
                    <article
                      key={clip.id}
                      className={`cf-card overflow-hidden rounded-2xl ${clip.selected ? "border-[var(--accent)]/40" : ""}`}
                    >
                      <div className="grid sm:grid-cols-[190px_minmax(0,1fr)]">
                        <div className="relative aspect-[9/16] max-h-[320px] bg-black sm:aspect-auto sm:max-h-none">
                          {clip.preview_url ? (
                            <video
                              src={clip.preview_url}
                              controls
                              playsInline
                              preload="metadata"
                              className="h-full w-full object-contain"
                              aria-label={`Preview clip ${clip.rank}`}
                            />
                          ) : (
                            <div className="grid h-full min-h-[160px] place-items-center text-white/50">
                              <Play size={24} />
                            </div>
                          )}
                          <span className="absolute left-2 top-2 rounded-md bg-black/70 px-2 py-1 text-[10px] text-white">
                            #{clip.rank} · {clip.score}/100
                          </span>
                        </div>
                        <div className="flex min-w-0 flex-col p-4">
                          <div className="flex items-start justify-between gap-3">
                            <div>
                              <p className="text-[10px] font-semibold uppercase tracking-[.12em] text-[var(--accent)]">
                                {clip.topic}
                              </p>
                              <h3 className="mt-1 line-clamp-2 text-sm font-medium">
                                {clip.hook_line}
                              </h3>
                            </div>
                            <label className="flex shrink-0 items-center gap-2 text-[10px]">
                              <input
                                aria-label={`Select clip ${clip.rank}`}
                                type="checkbox"
                                checked={clip.selected}
                                onChange={(event: ChangeEvent<HTMLInputElement>) =>
                                  updateClip(clip.id, "selected", event.target.checked)
                                }
                                className="accent-[var(--accent)]"
                              />
                              Select
                            </label>
                          </div>
                          <p className="cf-muted mt-3 text-xs leading-5">{clip.reason}</p>
                          <div className="mt-auto pt-5">
                            <Slider
                              value={[clip.start_seconds, clip.end_seconds]}
                              min={0}
                              max={job.duration_seconds ?? clip.end_seconds + 180}
                              step={0.1}
                              minStepsBetweenThumbs={50}
                              aria-label={`Clip ${clip.rank} trim range`}
                              thumbLabels={[`Clip ${clip.rank} start`, `Clip ${clip.rank} end`]}
                              onValueChange={(range) => {
                                if (range.length === 2) {
                                  updateClip(clip.id, "start_seconds", range[0]);
                                  updateClip(clip.id, "end_seconds", range[1]);
                                }
                              }}
                            />
                            <div className="grid grid-cols-2 gap-2">
                              <label className="block">
                                <span className="cf-muted mb-1 block text-[10px]">
                                  Start · {formatTime(clip.start_seconds)}
                                </span>
                                <input
                                  aria-label={`Clip ${clip.rank} start time`}
                                  type="number"
                                  min={0}
                                  max={job.duration_seconds ?? undefined}
                                  step={0.1}
                                  value={clip.start_seconds}
                                  onChange={(event) =>
                                    updateClip(clip.id, "start_seconds", Number(event.target.value))
                                  }
                                  className="cf-input py-2 text-xs"
                                />
                              </label>
                              <label className="block">
                                <span className="cf-muted mb-1 block text-[10px]">
                                  End · {formatTime(clip.end_seconds)}
                                </span>
                                <input
                                  aria-label={`Clip ${clip.rank} end time`}
                                  type="number"
                                  min={0}
                                  max={job.duration_seconds ?? undefined}
                                  step={0.1}
                                  value={clip.end_seconds}
                                  onChange={(event) =>
                                    updateClip(clip.id, "end_seconds", Number(event.target.value))
                                  }
                                  className="cf-input py-2 text-xs"
                                />
                              </label>
                            </div>
                            <p className="cf-subtle mt-2 text-[9px]">
                              Saved cut points snap to sentence edges so a word is never split.
                            </p>
                          </div>
                        </div>
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </section>
          )}

          {job.status === "ready" && (
            <section className="mt-8">
              <div className="flex items-end justify-between">
                <div>
                  <p className="cf-eyebrow">RENDERED CLIPS</p>
                  <h2 className="mt-1 text-xl font-medium">Ready to download</h2>
                </div>
                <a
                  href={`${API_BASE}/api/v1/jobs/${id}/download.zip`}
                  className="cf-primary flex items-center gap-1.5 rounded-lg px-3.5 py-2.5 text-xs font-semibold"
                >
                  <Download size={14} />
                  Download ZIP
                </a>
              </div>
              <div className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {clips
                  .filter((clip) => clip.rendered_url)
                  .map((clip) => (
                    <article key={clip.id} className="cf-card overflow-hidden rounded-xl">
                      <video
                        src={clip.rendered_url ?? undefined}
                        controls
                        playsInline
                        className="aspect-[9/16] max-h-[360px] w-full bg-black object-contain"
                      />
                      <div className="p-4">
                        <p className="text-xs font-medium">
                          Clip {clip.rank} · {clip.topic}
                        </p>
                        <a
                          className="cf-primary mt-3 flex items-center justify-center gap-2 rounded-lg px-3 py-2.5 text-xs font-semibold"
                          href={`${API_BASE}/api/v1/clips/${clip.id}/download`}
                        >
                          <Download size={14} />
                          Download clip
                        </a>
                      </div>
                    </article>
                  ))}
              </div>
            </section>
          )}

          <section className="mt-9">
            <h2 className="text-sm font-medium">Job timeline</h2>
            <div className="cf-card mt-3 divide-y divide-[var(--border)] rounded-xl">
              {events.length === 0 ? (
                <p className="cf-muted p-4 text-xs">No job events yet.</p>
              ) : (
                events
                  .slice()
                  .reverse()
                  .map((event) => (
                    <div key={event.id} className="flex items-start gap-3 p-4">
                      <span
                        className={`mt-1.5 size-1.5 shrink-0 rounded-full ${event.status === "failed" ? "bg-red-500" : event.status === "completed" ? "bg-[var(--accent)]" : "bg-sky-400"}`}
                      />
                      <div className="min-w-0 flex-1">
                        <p className="text-xs">{event.message}</p>
                        <p className="cf-subtle mt-1 text-[10px]">
                          {new Date(event.created_at).toLocaleString()} · {event.progress}%
                        </p>
                      </div>
                    </div>
                  ))
              )}
            </div>
          </section>
        </>
      )}
    </AppShell>
  );
}
