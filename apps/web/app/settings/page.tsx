"use client";

import { ChangeEvent, FormEvent, useEffect, useState } from "react";
import {
  Check,
  CircleAlert,
  Cloud,
  HardDrive,
  KeyRound,
  LoaderCircle,
  RefreshCw,
  Save,
  ShieldCheck,
  Upload,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { API_BASE, apiRequest, readableError } from "@/lib/api";

type ProviderKey = "openai" | "anthropic" | "gemini" | "image" | "tts";
type Settings = {
  llm_provider: "none" | "openai" | "anthropic" | "gemini" | "ollama";
  llm_model: string;
  image_provider: "local" | "openai";
  tts_provider: "local" | "openai";
  default_quality: 720 | 1080 | 1440 | 2160;
  retention_days: number;
  default_niche: string;
  caption_style: "word_highlight" | "minimal" | "karaoke";
  caption_font: string;
  caption_color: string;
  caption_position: "top" | "center" | "bottom";
  brand_kit: Record<string, unknown>;
  provider_keys: Record<ProviderKey, boolean>;
};
type Profile = {
  niche: string;
  goals: Record<string, unknown>;
  stats: Record<string, unknown>;
  brand_kit: Record<string, unknown>;
};
type Check = {
  ok: boolean;
  detail: string;
  optional?: boolean;
  objects?: number;
  bytes?: number;
  free_bytes?: number;
  total_bytes?: number;
};
type SystemReport = { status: string; checks: Record<string, Check> };
type ImportReceipt = { filename: string; row_count: number };

const initialSettings: Settings = {
  llm_provider: "none",
  llm_model: "",
  image_provider: "local",
  tts_provider: "local",
  default_quality: 1080,
  retention_days: 7,
  default_niche: "",
  caption_style: "word_highlight",
  caption_font: "DejaVu Sans",
  caption_color: "#FFFFFF",
  caption_position: "bottom",
  brand_kit: {},
  provider_keys: { openai: false, anthropic: false, gemini: false, image: false, tts: false },
};

const keyLabels: Record<ProviderKey, string> = {
  openai: "OpenAI text key",
  anthropic: "Anthropic text key",
  gemini: "Google Gemini text key",
  image: "OpenAI image generation key",
  tts: "OpenAI speech key",
};
const checkLabels: Record<string, string> = {
  api: "ClipForge API",
  database: "Database",
  queue: "Redis queue",
  ffmpeg: "FFmpeg",
  storage: "Object storage",
  disk: "Worker disk",
  llm: "Text provider",
};

function displayBytes(bytes = 0): string {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  if (bytes < 1024 ** 3) return `${(bytes / 1024 ** 2).toFixed(1)} MB`;
  return `${(bytes / 1024 ** 3).toFixed(2)} GB`;
}

export default function SettingsPage() {
  const [settings, setSettings] = useState<Settings>(initialSettings);
  const [report, setReport] = useState<SystemReport | null>(null);
  const [keys, setKeys] = useState<Partial<Record<ProviderKey, string>>>({});
  const [clearKeys, setClearKeys] = useState<ProviderKey[]>([]);
  const [goal, setGoal] = useState("");
  const [subscribers, setSubscribers] = useState("");
  const [averageViews, setAverageViews] = useState("");
  const [weeklyPosts, setWeeklyPosts] = useState("4");
  const [brandColor, setBrandColor] = useState("#D7F36A");
  const [brandFont, setBrandFont] = useState("DejaVu Sans");
  const [csv, setCsv] = useState<File | null>(null);
  const [importReceipt, setImportReceipt] = useState<ImportReceipt | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const refreshChecks = async () => {
    try {
      setReport(await apiRequest<SystemReport>("/system/check"));
    } catch (reason) {
      setError(readableError(reason));
    }
  };

  useEffect(() => {
    Promise.all([
      apiRequest<Settings>("/settings"),
      apiRequest<Profile>("/channel/profile"),
      apiRequest<SystemReport>("/system/check"),
    ])
      .then(([saved, channel, checks]) => {
        setSettings(saved);
        setGoal(String(channel.goals.primary_goal ?? ""));
        setSubscribers(String(channel.stats.subscribers ?? ""));
        setAverageViews(String(channel.stats.average_views ?? ""));
        setWeeklyPosts(String(channel.goals.weekly_post_target ?? 4));
        setBrandColor(String(channel.brand_kit.primary_color ?? "#D7F36A"));
        setBrandFont(String(channel.brand_kit.font ?? "DejaVu Sans"));
        setReport(checks);
      })
      .catch((reason) => setError(readableError(reason)))
      .finally(() => setLoading(false));
  }, []);

  const update = <K extends keyof Settings>(key: K, value: Settings[K]) =>
    setSettings((current) => ({ ...current, [key]: value }));

  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const providerKeys: Partial<Record<ProviderKey, string | null>> = {};
      for (const provider of ["openai", "anthropic", "gemini", "image", "tts"] as ProviderKey[]) {
        if (clearKeys.includes(provider)) providerKeys[provider] = null;
        else if (keys[provider]?.trim()) providerKeys[provider] = keys[provider]!.trim();
      }
      const saved = await apiRequest<Settings>("/settings", {
        method: "PUT",
        body: JSON.stringify({
          ...settings,
          provider_keys: providerKeys,
          brand_kit: { primary_color: brandColor, font: brandFont },
        }),
      });
      await apiRequest<Profile>("/channel/profile", {
        method: "PUT",
        body: JSON.stringify({
          niche: settings.default_niche,
          goals: { primary_goal: goal, weekly_post_target: Number(weeklyPosts) || 0 },
          stats: {
            subscribers: Number(subscribers) || 0,
            average_views: Number(averageViews) || 0,
          },
          brand_kit: { primary_color: brandColor, font: brandFont },
        }),
      });
      setSettings(saved);
      setKeys({});
      setClearKeys([]);
      setNotice("Settings and channel profile saved. Provider keys were encrypted before storage.");
      await refreshChecks();
    } catch (reason) {
      setError(readableError(reason));
    } finally {
      setSaving(false);
    }
  };

  const importCsv = async () => {
    if (!csv) return;
    setError("");
    setNotice("");
    const body = new FormData();
    body.set("file", csv);
    try {
      const response = await fetch(`${API_BASE}/api/v1/analytics/import`, {
        method: "POST",
        credentials: "include",
        body,
        cache: "no-store",
      });
      if (!response.ok) {
        const data = (await response.json().catch(() => ({}))) as { detail?: string };
        throw new Error(data.detail ?? `Import failed (${response.status}).`);
      }
      const receipt = (await response.json()) as ImportReceipt;
      setImportReceipt(receipt);
      setNotice(
        `Imported ${receipt.row_count} rows from ${receipt.filename}. The Analytics agent can now use them.`,
      );
      setCsv(null);
    } catch (reason) {
      setError(readableError(reason));
    }
  };

  const toggleClear = (provider: ProviderKey) =>
    setClearKeys((current) =>
      current.includes(provider)
        ? current.filter((key) => key !== provider)
        : [...current, provider],
    );

  return (
    <AppShell>
      <div>
        <p className="cf-eyebrow">YOUR LOCAL WORKSPACE</p>
        <h1 className="mt-2 text-[28px] font-medium tracking-[-.04em]">Settings</h1>
        <p className="cf-muted mt-1 text-xs">
          Manage AI providers, defaults, brand details, analytics, and service health.
        </p>
      </div>
      {error && (
        <p role="alert" className="cf-alert mt-5 flex items-center gap-2 text-xs text-red-500">
          <CircleAlert size={15} />
          {error}
        </p>
      )}
      {notice && (
        <p
          role="status"
          className="cf-alert mt-5 flex items-center gap-2 text-xs text-[var(--accent)]"
        >
          <Check size={15} />
          {notice}
        </p>
      )}
      {loading ? (
        <div className="cf-card mt-6 flex items-center gap-2 rounded-xl p-6 text-xs">
          <LoaderCircle className="animate-spin" size={15} />
          Loading workspace settings…
        </div>
      ) : (
        <form
          onSubmit={(event) => void save(event)}
          className="mt-6 grid gap-5 xl:grid-cols-[minmax(0,1fr)_340px]"
        >
          <div className="space-y-5">
            <section className="cf-card rounded-2xl p-5 md:p-6">
              <div className="flex items-center gap-2">
                <KeyRound size={16} className="text-[var(--accent)]" />
                <h2 className="text-sm font-medium">AI providers</h2>
              </div>
              <p className="cf-muted mt-1 text-[10px] leading-4">
                Credentials are encrypted at rest with APP_SECRET_KEY. Keys are write-only and never
                returned to this page.
              </p>
              <div className="mt-4 grid gap-3 md:grid-cols-2">
                <label className="text-[10px]">
                  Text generation provider
                  <select
                    value={settings.llm_provider}
                    onChange={(e) =>
                      update("llm_provider", e.target.value as Settings["llm_provider"])
                    }
                    className="cf-input mt-1.5 text-xs"
                  >
                    <option value="none">Local fallback</option>
                    <option value="openai">OpenAI</option>
                    <option value="anthropic">Anthropic</option>
                    <option value="gemini">Google Gemini</option>
                    <option value="ollama">Ollama</option>
                  </select>
                </label>
                <label className="text-[10px]">
                  Model name
                  <input
                    value={settings.llm_model}
                    onChange={(e) => update("llm_model", e.target.value)}
                    placeholder="Provider default"
                    className="cf-input mt-1.5 text-xs"
                  />
                </label>
              </div>
              <div className="mt-4 grid gap-3 md:grid-cols-2">
                {(["openai", "anthropic", "gemini"] as ProviderKey[]).map((provider) => (
                  <div key={provider} className="cf-card-raised rounded-xl p-3">
                    <label className="block text-[10px] font-medium">
                      {keyLabels[provider]}
                      <input
                        type="password"
                        autoComplete="new-password"
                        value={keys[provider] ?? ""}
                        onChange={(e) =>
                          setKeys((current) => ({ ...current, [provider]: e.target.value }))
                        }
                        placeholder={
                          settings.provider_keys[provider]
                            ? "Saved · enter to replace"
                            : "Paste provider key"
                        }
                        className="cf-input mt-1.5 text-xs"
                      />
                    </label>
                    <div className="mt-2 flex items-center justify-between">
                      <span className="cf-subtle text-[9px]">
                        {settings.provider_keys[provider] ? "Key configured" : "Optional"}
                      </span>
                      {settings.provider_keys[provider] && (
                        <button
                          type="button"
                          onClick={() => toggleClear(provider)}
                          className={`text-[9px] ${clearKeys.includes(provider) ? "text-red-500" : "cf-muted"}`}
                        >
                          {clearKeys.includes(provider) ? "Will remove" : "Remove key"}
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
              <div className="mt-4 grid gap-3 md:grid-cols-2">
                <label className="text-[10px]">
                  Image generation
                  <select
                    value={settings.image_provider}
                    onChange={(e) =>
                      update("image_provider", e.target.value as Settings["image_provider"])
                    }
                    className="cf-input mt-1.5 text-xs"
                  >
                    <option value="local">Local animated cards</option>
                    <option value="openai">OpenAI Images</option>
                  </select>
                </label>
                <label className="text-[10px]">
                  Voice generation
                  <select
                    value={settings.tts_provider}
                    onChange={(e) =>
                      update("tts_provider", e.target.value as Settings["tts_provider"])
                    }
                    className="cf-input mt-1.5 text-xs"
                  >
                    <option value="local">Local eSpeak voice</option>
                    <option value="openai">OpenAI Speech</option>
                  </select>
                </label>
              </div>
              <div className="mt-3 grid gap-3 md:grid-cols-2">
                {(["image", "tts"] as ProviderKey[]).map((provider) => (
                  <div key={provider} className="cf-card-raised rounded-xl p-3">
                    <label className="block text-[10px] font-medium">
                      {keyLabels[provider]}
                      <input
                        type="password"
                        autoComplete="new-password"
                        value={keys[provider] ?? ""}
                        onChange={(e) =>
                          setKeys((current) => ({ ...current, [provider]: e.target.value }))
                        }
                        placeholder={
                          settings.provider_keys[provider]
                            ? "Saved · enter to replace"
                            : "Reuses OpenAI key if empty"
                        }
                        className="cf-input mt-1.5 text-xs"
                      />
                    </label>
                    <span className="cf-subtle mt-2 block text-[9px]">
                      {settings.provider_keys[provider] ? "Key configured" : "Optional"}
                    </span>
                  </div>
                ))}
              </div>
            </section>

            <section className="cf-card rounded-2xl p-5 md:p-6">
              <div className="flex items-center gap-2">
                <Save size={16} className="text-[var(--accent)]" />
                <h2 className="text-sm font-medium">Creator defaults</h2>
              </div>
              <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                <label className="text-[10px]">
                  Channel niche
                  <input
                    value={settings.default_niche}
                    onChange={(e) => update("default_niche", e.target.value)}
                    maxLength={300}
                    className="cf-input mt-1.5 text-xs"
                  />
                </label>
                <label className="text-[10px]">
                  Primary growth goal
                  <input
                    value={goal}
                    onChange={(e) => setGoal(e.target.value)}
                    placeholder="e.g. reach 10k subscribers"
                    className="cf-input mt-1.5 text-xs"
                  />
                </label>
                <label className="text-[10px]">
                  Posts per week
                  <input
                    type="number"
                    min={1}
                    max={100}
                    value={weeklyPosts}
                    onChange={(e) => setWeeklyPosts(e.target.value)}
                    className="cf-input mt-1.5 text-xs"
                  />
                </label>
                <label className="text-[10px]">
                  Current subscribers
                  <input
                    type="number"
                    min={0}
                    value={subscribers}
                    onChange={(e) => setSubscribers(e.target.value)}
                    className="cf-input mt-1.5 text-xs"
                  />
                </label>
                <label className="text-[10px]">
                  Average views per video
                  <input
                    type="number"
                    min={0}
                    value={averageViews}
                    onChange={(e) => setAverageViews(e.target.value)}
                    className="cf-input mt-1.5 text-xs"
                  />
                </label>
                <label className="text-[10px]">
                  Default output quality
                  <select
                    value={settings.default_quality}
                    onChange={(e) =>
                      update(
                        "default_quality",
                        Number(e.target.value) as Settings["default_quality"],
                      )
                    }
                    className="cf-input mt-1.5 text-xs"
                  >
                    <option value={720}>720p</option>
                    <option value={1080}>1080p</option>
                    <option value={1440}>1440p</option>
                    <option value={2160}>4K · 2160p</option>
                  </select>
                </label>
                <label className="text-[10px]">
                  File retention days
                  <input
                    type="number"
                    min={1}
                    max={365}
                    value={settings.retention_days}
                    onChange={(e) => update("retention_days", Number(e.target.value))}
                    className="cf-input mt-1.5 text-xs"
                  />
                </label>
                <label className="text-[10px]">
                  Caption style
                  <select
                    value={settings.caption_style}
                    onChange={(e) =>
                      update("caption_style", e.target.value as Settings["caption_style"])
                    }
                    className="cf-input mt-1.5 text-xs"
                  >
                    <option value="word_highlight">Word highlight</option>
                    <option value="minimal">Minimal</option>
                    <option value="karaoke">Karaoke</option>
                  </select>
                </label>
                <label className="text-[10px]">
                  Caption position
                  <select
                    value={settings.caption_position}
                    onChange={(e) =>
                      update("caption_position", e.target.value as Settings["caption_position"])
                    }
                    className="cf-input mt-1.5 text-xs"
                  >
                    <option value="top">Top</option>
                    <option value="center">Center</option>
                    <option value="bottom">Bottom</option>
                  </select>
                </label>
                <label className="text-[10px]">
                  Caption font
                  <input
                    value={settings.caption_font}
                    onChange={(e) => update("caption_font", e.target.value)}
                    className="cf-input mt-1.5 text-xs"
                  />
                </label>
                <label className="text-[10px]">
                  Caption color
                  <input
                    type="color"
                    value={settings.caption_color}
                    onChange={(e) => update("caption_color", e.target.value)}
                    className="cf-input mt-1.5 h-[42px] p-1.5"
                  />
                </label>
                <label className="text-[10px]">
                  Brand accent
                  <input
                    type="color"
                    value={brandColor}
                    onChange={(e) => setBrandColor(e.target.value)}
                    className="cf-input mt-1.5 h-[42px] p-1.5"
                  />
                </label>
                <label className="text-[10px]">
                  Brand font
                  <input
                    value={brandFont}
                    onChange={(e) => setBrandFont(e.target.value)}
                    className="cf-input mt-1.5 text-xs"
                  />
                </label>
              </div>
            </section>

            <section className="cf-card rounded-2xl p-5 md:p-6">
              <div className="flex items-center gap-2">
                <Upload size={16} className="text-[var(--accent)]" />
                <h2 className="text-sm font-medium">YouTube Studio analytics</h2>
              </div>
              <p className="cf-muted mt-1 text-[10px]">
                Import a CSV export so the Analytics agent can identify patterns in your channel
                results.
              </p>
              <div className="mt-4 flex flex-wrap items-center gap-3">
                <input
                  type="file"
                  accept=".csv,text/csv"
                  aria-label="Choose YouTube Studio analytics CSV"
                  onChange={(event: ChangeEvent<HTMLInputElement>) =>
                    setCsv(event.target.files?.[0] ?? null)
                  }
                  className="cf-input max-w-md text-xs file:mr-3 file:border-0 file:bg-transparent file:text-[10px]"
                />
                <button
                  type="button"
                  onClick={() => void importCsv()}
                  disabled={!csv}
                  className="cf-secondary flex items-center gap-2 rounded-lg px-3.5 py-2.5 text-xs"
                >
                  <Upload size={13} />
                  Import CSV
                </button>
              </div>
              {importReceipt && (
                <p className="cf-muted mt-3 text-[10px]">
                  Last import: {importReceipt.filename} · {importReceipt.row_count.toLocaleString()}{" "}
                  rows
                </p>
              )}
            </section>
            <button
              type="submit"
              disabled={saving}
              className="cf-primary flex items-center gap-2 rounded-lg px-5 py-3 text-xs font-semibold"
            >
              {saving ? <LoaderCircle size={14} className="animate-spin" /> : <Save size={14} />}
              {saving ? "Saving…" : "Save settings"}
            </button>
          </div>

          <aside className="space-y-4">
            <section className="cf-card rounded-2xl p-5">
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <ShieldCheck size={16} className="text-[var(--accent)]" />
                  <h2 className="text-sm font-medium">System check</h2>
                </div>
                <button
                  type="button"
                  onClick={() => void refreshChecks()}
                  className="cf-icon-button size-8"
                  aria-label="Refresh system check"
                >
                  <RefreshCw size={14} />
                </button>
              </div>
              <p
                className={`mt-2 text-[10px] ${report?.status === "ready" ? "text-[var(--accent)]" : "text-amber-500"}`}
              >
                {report?.status === "ready"
                  ? "All required services are ready."
                  : "Some required services need attention."}
              </p>
              <div className="mt-4 space-y-3">
                {Object.entries(report?.checks ?? {}).map(([key, check]) => (
                  <div key={key}>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[10px]">{checkLabels[key] ?? key}</span>
                      <span
                        className={`cf-tag ${check.ok ? "text-[var(--accent)]" : check.optional ? "" : "text-red-400"}`}
                      >
                        {check.ok ? "Ready" : check.optional ? "Optional" : "Needs attention"}
                      </span>
                    </div>
                    <p className="cf-subtle mt-1 text-[9px] leading-4">{check.detail}</p>
                    {key === "storage" && check.bytes !== undefined && (
                      <div className="mt-2 flex items-center gap-1.5 text-[9px] text-[var(--muted)]">
                        <Cloud size={10} />
                        {check.objects ?? 0} objects · {displayBytes(check.bytes)}
                      </div>
                    )}
                    {key === "disk" && check.free_bytes !== undefined && (
                      <div className="mt-2 flex items-center gap-1.5 text-[9px] text-[var(--muted)]">
                        <HardDrive size={10} />
                        {displayBytes(check.free_bytes)} free
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </section>
            <section className="cf-card rounded-xl p-4">
              <h3 className="text-xs font-medium">Privacy and storage</h3>
              <p className="cf-muted mt-1.5 text-[10px] leading-4">
                Source videos stay in private object storage only while processing and are removed
                after rendering. Generated files expire after the retention window above.
              </p>
              <p className="cf-subtle mt-2 text-[9px]">
                Downloads are streamed back to your browser; this workspace does not copy source
                videos into its permanent files.
              </p>
            </section>
          </aside>
        </form>
      )}
    </AppShell>
  );
}
