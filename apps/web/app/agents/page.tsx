"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  ArrowRight,
  Bot,
  Check,
  ChevronRight,
  CircleAlert,
  Clock3,
  LoaderCircle,
  Play,
  RefreshCw,
  Send,
  Sparkles,
  Video,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { API_BASE, apiRequest, readableError } from "@/lib/api";

type AgentType =
  "strategist" | "planner" | "script" | "video" | "seo" | "analytics" | "repurposing";
type AgentInfo = { id: AgentType; name: string; description: string };
type AgentRun = {
  id: string;
  agent_type: AgentType;
  input_json: Record<string, unknown>;
  result_json: Record<string, unknown>;
  status: string;
  error_summary: string | null;
  started_at: string;
  steps: {
    id: string;
    tool_name: string;
    input_json: Record<string, unknown>;
    output_json: Record<string, unknown>;
  }[];
};
type Profile = {
  niche: string;
  goals: Record<string, unknown>;
  stats: Record<string, unknown>;
  brand_kit: Record<string, unknown>;
};

const fallbackAgents: AgentInfo[] = [
  {
    id: "strategist",
    name: "Channel strategist",
    description: "Build a 12 month growth roadmap with monthly goals and KPIs.",
  },
  {
    id: "planner",
    name: "Daily content planner",
    description: "Plan today's posts and a complete week of content.",
  },
  {
    id: "script",
    name: "Script and story writer",
    description: "Write scene-by-scene scripts with narration and visual prompts.",
  },
  {
    id: "video",
    name: "AI video producer",
    description: "Turn a storyboard into a narrated, captioned vertical video.",
  },
  {
    id: "seo",
    name: "YouTube SEO advisor",
    description: "Explore keywords, titles, descriptions, tags, and thumbnail ideas.",
  },
  {
    id: "analytics",
    name: "Channel analytics advisor",
    description: "Use an uploaded YouTube Studio CSV to find practical experiments.",
  },
  {
    id: "repurposing",
    name: "Content repurposing planner",
    description: "Turn one topic into seven days of shorts and community posts.",
  },
];

const labels: Record<string, string> = {
  summary: "Summary",
  months: "12 month roadmap",
  suggestions: "Post suggestions",
  scenes: "Scene-by-scene script",
  visual_style: "Visual direction",
  voiceover: "Voiceover",
  keyword_ideas: "Keyword ideas",
  title_options: "Title options",
  description: "Description",
  hashtags: "Hashtags",
  thumbnail_concepts: "Thumbnail concepts",
  ab_test_titles: "A/B title tests",
  patterns: "Patterns in the data",
  recommendations: "Recommended experiments",
  metrics: "Metrics reviewed",
  week: "Your week",
};

function displayValue(value: unknown): string {
  if (typeof value === "string" || typeof value === "number") return String(value);
  if (Array.isArray(value))
    return value
      .map((item) =>
        typeof item === "object" && item !== null
          ? Object.values(item as Record<string, unknown>)
              .filter((v) => typeof v === "string" || typeof v === "number")
              .join(" · ")
          : String(item),
      )
      .join("\n");
  return JSON.stringify(value, null, 2);
}

export default function AgentsPage() {
  const [agents, setAgents] = useState(fallbackAgents);
  const [selected, setSelected] = useState<AgentType>("strategist");
  const [profile, setProfile] = useState<Profile>({
    niche: "",
    goals: {},
    stats: {},
    brand_kit: {},
  });
  const [runs, setRuns] = useState<AgentRun[]>([]);
  const [activeRun, setActiveRun] = useState<AgentRun | null>(null);
  const [prompt, setPrompt] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      const [agentRows, runRows, channel] = await Promise.all([
        apiRequest<AgentInfo[]>("/agents"),
        apiRequest<AgentRun[]>("/agents/runs"),
        apiRequest<Profile>("/channel/profile"),
      ]);
      setAgents(agentRows);
      setRuns(runRows);
      setProfile(channel);
      if (runRows.length) setActiveRun((current) => current ?? runRows[0]);
      setError("");
    } catch (reason) {
      setError(readableError(reason));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => void refresh(), 0);
    return () => window.clearTimeout(timer);
  }, [refresh]);

  useEffect(() => {
    if (
      !activeRun ||
      activeRun.agent_type !== "video" ||
      !["queued", "rendering"].includes(String(activeRun.result_json.rendering_status))
    )
      return;
    const timer = window.setInterval(() => {
      apiRequest<AgentRun>(`/agents/runs/${activeRun.id}`)
        .then(setActiveRun)
        .catch(() => undefined);
      apiRequest<AgentRun[]>("/agents/runs")
        .then(setRuns)
        .catch(() => undefined);
    }, 4000);
    return () => window.clearInterval(timer);
  }, [activeRun]);

  const run = async (chat: boolean) => {
    const message = prompt.trim();
    if (!message && ["script", "video", "seo", "repurposing"].includes(selected)) {
      setError("Add a topic or short brief so the agent has something specific to work with.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const response = chat
        ? await apiRequest<AgentRun>("/agents/chat", {
            method: "POST",
            body: JSON.stringify({
              agent_type: selected,
              message: message || `Help me plan my ${profile.niche || "channel"}.`,
            }),
          })
        : await apiRequest<AgentRun>(`/agents/${selected}/run`, {
            method: "POST",
            body: JSON.stringify({
              input: { brief: message, topic: message, goal: message, niche: profile.niche },
            }),
          });
      setActiveRun(response);
      setRuns((current) => [response, ...current.filter((item) => item.id !== response.id)]);
      setPrompt("");
      void refresh();
    } catch (reason) {
      setError(readableError(reason));
    } finally {
      setBusy(false);
    }
  };

  const openRun = async (id: string) => {
    try {
      setActiveRun(await apiRequest<AgentRun>(`/agents/runs/${id}`));
    } catch (reason) {
      setError(readableError(reason));
    }
  };

  const output = activeRun?.result_json ?? {};
  const hidden = new Set([
    "provider_path",
    "rendering_status",
    "download_available",
    "width",
    "height",
    "captions",
    "music",
    "duration_seconds",
    "image_fallback_scenes",
    "voice_fallback_scenes",
  ]);

  return (
    <AppShell>
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="cf-eyebrow">CHANNEL GROWTH WORKSPACE</p>
          <h1 className="mt-2 text-[28px] font-medium tracking-[-.04em]">AI agents</h1>
          <p className="cf-muted mt-1 max-w-2xl text-xs">
            Plan, write, test, and repurpose channel content. Runs are saved with a reviewable tool
            log.
          </p>
        </div>
        <Link
          href="/calendar"
          className="cf-secondary flex w-fit items-center gap-2 rounded-lg px-3.5 py-2.5 text-xs"
        >
          Open content calendar <ArrowRight size={14} />
        </Link>
      </div>
      {error && (
        <p role="alert" className="cf-alert mt-5 flex items-center gap-2 text-xs text-red-500">
          <CircleAlert size={15} />
          {error}
        </p>
      )}

      <div className="mt-7 grid gap-5 xl:grid-cols-[250px_minmax(0,1fr)_260px]">
        <section className="space-y-2" aria-label="Available agents">
          <p className="cf-eyebrow px-1 pb-1">AGENT TOOLKIT</p>
          {agents.map((agent) => (
            <button
              key={agent.id}
              onClick={() => {
                setSelected(agent.id);
                setActiveRun(null);
              }}
              className={`cf-card w-full rounded-xl p-3 text-left transition ${selected === agent.id ? "border-[var(--accent)]/60" : ""}`}
              aria-pressed={selected === agent.id}
            >
              <span className="flex items-center gap-2 text-xs font-medium">
                <Sparkles size={14} className="text-[var(--accent)]" />
                {agent.name}
              </span>
              <span className="cf-muted mt-1.5 block text-[10px] leading-4">
                {agent.description}
              </span>
            </button>
          ))}
          <div className="cf-card rounded-xl p-3">
            <p className="cf-eyebrow">CHANNEL PROFILE</p>
            <p className="mt-2 text-xs font-medium">
              {profile.niche || "Add your channel details"}
            </p>
            <p className="cf-muted mt-1 text-[10px]">
              {profile.niche
                ? "Your niche is included in agent context."
                : "Set your niche and goals in Settings."}
            </p>
            <Link
              href="/settings"
              className="mt-3 inline-flex items-center gap-1 text-[10px] text-[var(--accent)]"
            >
              Edit profile <ChevronRight size={12} />
            </Link>
          </div>
        </section>

        <section className="min-w-0 space-y-4" aria-label="Agent workspace">
          <div className="cf-card rounded-2xl p-4 md:p-5">
            <div className="flex items-center gap-3">
              <span className="cf-brand-icon">
                <Bot size={18} />
              </span>
              <div>
                <h2 className="text-sm font-medium">
                  {agents.find((agent) => agent.id === selected)?.name}
                </h2>
                <p className="cf-muted mt-0.5 text-[10px]">
                  {agents.find((agent) => agent.id === selected)?.description}
                </p>
              </div>
            </div>
            <label className="mt-5 block">
              <span className="cf-muted mb-1.5 block text-[10px]">
                What should this agent work on?
              </span>
              <textarea
                value={prompt}
                onChange={(event) => setPrompt(event.target.value)}
                rows={4}
                maxLength={8000}
                placeholder={
                  selected === "strategist"
                    ? "e.g. Grow a practical home cooking channel to 10,000 subscribers with two Shorts and one long video each week."
                    : "Add a topic, goal, analytics question, or source video brief…"
                }
                className="cf-input resize-y text-xs leading-5"
              />
            </label>
            <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
              <p className="cf-subtle text-[10px]">
                {selected === "analytics"
                  ? "Upload a YouTube Studio CSV in Settings to include your channel data."
                  : "Provider keys are optional; local generation is available without them."}
              </p>
              <div className="flex gap-2">
                <button
                  onClick={() => void run(true)}
                  disabled={busy}
                  className="cf-secondary flex items-center gap-2 rounded-lg px-3.5 py-2.5 text-xs"
                >
                  <Send size={13} />
                  Chat
                </button>
                <button
                  onClick={() => void run(false)}
                  disabled={busy}
                  className="cf-primary flex items-center gap-2 rounded-lg px-3.5 py-2.5 text-xs font-semibold"
                >
                  {busy ? <LoaderCircle className="animate-spin" size={14} /> : <Play size={13} />}
                  {busy ? "Working…" : "Run agent"}
                </button>
              </div>
            </div>
          </div>

          {activeRun && (
            <article className="cf-card rounded-2xl p-4 md:p-5" aria-live="polite">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="cf-eyebrow">
                    {activeRun.status === "completed"
                      ? "COMPLETED RUN"
                      : activeRun.status.toUpperCase()}
                  </p>
                  <h2 className="mt-1 text-sm font-medium">
                    {activeRun.result_json.summary
                      ? String(activeRun.result_json.summary)
                      : "Agent result"}
                  </h2>
                  <p className="cf-subtle mt-1 text-[10px]">
                    {new Date(activeRun.started_at).toLocaleString()} ·{" "}
                    {activeRun.result_json.provider_path === "configured_provider"
                      ? "Configured provider"
                      : "Local fallback"}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  {activeRun.agent_type === "video" && (
                    <span className="cf-tag flex items-center gap-1.5">
                      <Video size={12} />
                      {String(activeRun.result_json.rendering_status ?? "storyboard_ready")}
                    </span>
                  )}
                  {activeRun.agent_type === "video" &&
                    activeRun.result_json.download_available === true && (
                      <a
                        href={`${API_BASE}/api/v1/agents/runs/${activeRun.id}/download`}
                        className="cf-primary flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold"
                      >
                        <Video size={13} />
                        Download MP4
                      </a>
                    )}
                  {activeRun.agent_type === "video" &&
                    ["failed", "unavailable"].includes(
                      String(activeRun.result_json.rendering_status),
                    ) && (
                      <button
                        onClick={() =>
                          apiRequest<AgentRun>(`/agents/runs/${activeRun.id}/retry`, {
                            method: "POST",
                          })
                            .then(setActiveRun)
                            .catch((reason) => setError(readableError(reason)))
                        }
                        className="cf-secondary flex items-center gap-2 rounded-lg px-3 py-2 text-xs"
                      >
                        <RefreshCw size={12} />
                        Retry video
                      </button>
                    )}
                </div>
              </div>
              {activeRun.error_summary && (
                <p className="mt-3 text-xs text-amber-500">{activeRun.error_summary}</p>
              )}
              <div className="mt-4 grid gap-3 md:grid-cols-2">
                {Object.entries(output)
                  .filter(([key]) => !hidden.has(key) && key !== "summary")
                  .map(([key, value]) => (
                    <div key={key} className="cf-card-raised min-w-0 rounded-xl p-3">
                      <h3 className="text-[10px] font-semibold uppercase tracking-wide text-[var(--accent)]">
                        {labels[key] ?? key.replaceAll("_", " ")}
                      </h3>
                      <pre className="cf-muted mt-2 whitespace-pre-wrap break-words font-sans text-[11px] leading-5">
                        {displayValue(value)}
                      </pre>
                    </div>
                  ))}
              </div>
              <details className="mt-4">
                <summary className="cf-muted flex cursor-pointer list-none items-center gap-2 text-[10px]">
                  <Activity size={13} />
                  Review agent steps ({activeRun.steps?.length ?? 0})
                </summary>
                <div className="mt-3 space-y-2">
                  {activeRun.steps?.length ? (
                    activeRun.steps.map((step, index) => (
                      <div
                        key={step.id}
                        className="cf-card-raised flex items-start gap-3 rounded-lg p-3"
                      >
                        <span className="cf-brand-icon size-6 text-[10px]">{index + 1}</span>
                        <div>
                          <p className="text-[10px] font-medium">
                            {step.tool_name.replaceAll("_", " ")}
                          </p>
                          <p className="cf-muted mt-1 text-[10px]">
                            {Object.entries(step.output_json)
                              .map(([key, value]) => `${key}: ${String(value)}`)
                              .join(" · ")}
                          </p>
                        </div>
                        <Check className="ml-auto text-[var(--accent)]" size={14} />
                      </div>
                    ))
                  ) : (
                    <p className="cf-muted text-[10px]">
                      Load a run from history to view its recorded tools.
                    </p>
                  )}
                </div>
              </details>
            </article>
          )}
          {!activeRun && (
            <div className="cf-card rounded-2xl p-10 text-center">
              <Sparkles className="mx-auto text-[var(--accent)]" size={23} />
              <h2 className="mt-3 text-sm font-medium">Ready when you are</h2>
              <p className="cf-muted mt-1 text-xs">
                Choose an agent, add your context, and run it to create a reviewable result.
              </p>
            </div>
          )}
        </section>

        <aside className="space-y-3" aria-label="Recent agent runs">
          <div className="flex items-center justify-between">
            <p className="cf-eyebrow">RECENT RUNS</p>
            <Clock3 size={13} className="cf-subtle" />
          </div>
          {loading ? (
            <div className="cf-card rounded-xl p-4">
              <LoaderCircle size={14} className="animate-spin" />
            </div>
          ) : runs.length ? (
            runs.slice(0, 12).map((item) => (
              <button
                key={item.id}
                onClick={() => void openRun(item.id)}
                className={`cf-card w-full rounded-xl p-3 text-left ${activeRun?.id === item.id ? "border-[var(--accent)]/50" : ""}`}
              >
                <span className="block text-xs font-medium">
                  {fallbackAgents.find((agent) => agent.id === item.agent_type)?.name ??
                    item.agent_type}
                </span>
                <span className="cf-muted mt-1 block truncate text-[10px]">
                  {String(item.result_json.summary ?? item.input_json.topic ?? "Agent run")}
                </span>
                <span className="cf-subtle mt-1.5 flex items-center gap-1 text-[9px]">
                  <Clock3 size={10} />
                  {new Date(item.started_at).toLocaleString()}
                </span>
              </button>
            ))
          ) : (
            <div className="cf-card rounded-xl p-4">
              <p className="cf-muted text-[10px]">Your agent history will appear here.</p>
            </div>
          )}
          <div className="cf-card rounded-xl p-3.5">
            <p className="text-xs font-medium">Daily planning</p>
            <p className="cf-muted mt-1.5 text-[10px] leading-4">
              The planner refreshes automatically at 6:00 AM Asia/Karachi while the services are
              running.
            </p>
            <Link
              href="/calendar"
              className="mt-3 inline-flex items-center gap-1 text-[10px] text-[var(--accent)]"
            >
              Today’s plan <ArrowRight size={12} />
            </Link>
          </div>
        </aside>
      </div>
    </AppShell>
  );
}
