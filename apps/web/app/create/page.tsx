"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { ArrowLeft, ArrowRight, Check, LoaderCircle, ShieldAlert } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { apiRequest, formatDuration, readableError } from "@/lib/api";

type Format = {
  format_id: string;
  height: number;
  width: number | null;
  extension: string;
  fps: number | null;
  dynamic_range: string;
  hdr: boolean;
  has_audio: boolean;
};
type Metadata = {
  url: string;
  video_id: string;
  title: string;
  channel: string;
  duration_seconds: number;
  thumbnail_url: string | null;
  formats: Format[];
  available_heights: number[];
  max_height: number | null;
  hdr_available: boolean;
};
type Options = {
  clip_length_seconds: number;
  quality: 720 | 1080 | 1440 | 2160;
  hdr: boolean;
  aspect_ratio: "9:16" | "1:1" | "4:5" | "16:9";
  captions: boolean;
  caption_style: "word_highlight" | "minimal" | "karaoke";
  caption_font: string;
  caption_color: string;
  caption_position: "top" | "center" | "bottom";
  language_override: string;
  auto_reframe: boolean;
  background_blur: boolean;
  max_clips: number;
  niche_hint: string;
};
type JobResult = { id: string };
type CreatorDefaults = {
  default_quality: Options["quality"];
  default_niche: string;
  caption_style: Options["caption_style"];
  caption_font: string;
  caption_color: string;
  caption_position: Options["caption_position"];
};

const initialOptions: Options = {
  clip_length_seconds: 30,
  quality: 1080,
  hdr: false,
  aspect_ratio: "9:16",
  captions: true,
  caption_style: "word_highlight",
  caption_font: "DejaVu Sans",
  caption_color: "#FFFFFF",
  caption_position: "bottom",
  language_override: "",
  auto_reframe: true,
  background_blur: false,
  max_clips: 8,
  niche_hint: "",
};

export default function CreatePage() {
  const router = useRouter();
  const [url, setUrl] = useState(() =>
    typeof window === "undefined"
      ? ""
      : (new URLSearchParams(window.location.search).get("url") ?? ""),
  );
  const [metadata, setMetadata] = useState<Metadata | null>(null);
  const [options, setOptions] = useState<Options>(initialOptions);
  const [customLength, setCustomLength] = useState(75);
  const [customSelected, setCustomSelected] = useState(false);
  const [consent, setConsent] = useState(false);
  const [loading, setLoading] = useState(false);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    apiRequest<CreatorDefaults>("/settings")
      .then((defaults) => {
        setOptions((current) => ({
          ...current,
          quality: defaults.default_quality,
          niche_hint: defaults.default_niche,
          caption_style: defaults.caption_style,
          caption_font: defaults.caption_font,
          caption_color: defaults.caption_color,
          caption_position: defaults.caption_position,
        }));
      })
      .catch(() => undefined);
  }, []);

  const update = <K extends keyof Options>(key: K, value: Options[K]) =>
    setOptions((current) => ({ ...current, [key]: value }));

  const inspect = async (event?: FormEvent<HTMLFormElement>) => {
    event?.preventDefault();
    if (!url.trim()) {
      setError("Paste a YouTube video link first.");
      return;
    }
    setError("");
    setLoading(true);
    setMetadata(null);
    try {
      const result = await apiRequest<Metadata>("/videos/metadata", {
        method: "POST",
        body: JSON.stringify({ url }),
      });
      setMetadata(result);
      setUrl(result.url);
    } catch (reason) {
      setError(readableError(reason));
    } finally {
      setLoading(false);
    }
  };

  const create = async () => {
    if (!metadata || !consent) return;
    setCreating(true);
    setError("");
    const finalOptions = {
      ...options,
      clip_length_seconds: customSelected ? customLength : options.clip_length_seconds,
      language_override: options.language_override.trim() || null,
    };
    try {
      const job = await apiRequest<JobResult>("/jobs", {
        method: "POST",
        body: JSON.stringify({ source_url: metadata.url, consent: true, options: finalOptions }),
      });
      router.push(`/jobs/${job.id}`);
    } catch (reason) {
      setError(readableError(reason));
    } finally {
      setCreating(false);
    }
  };

  return (
    <AppShell>
      <div className="mb-7">
        <Link
          href="/"
          className="cf-muted inline-flex items-center gap-1.5 text-xs hover:text-[var(--foreground)]"
        >
          <ArrowLeft size={14} />
          Back to overview
        </Link>
        <p className="cf-eyebrow mt-6">SHORTS STUDIO · NEW PROJECT</p>
        <h1 className="mt-2 text-[28px] font-medium tracking-[-.045em]">
          Find your next great moment
        </h1>
        <p className="cf-muted mt-2 text-sm">
          Choose a video and set your clip preferences. You’ll review suggestions before rendering.
        </p>
      </div>

      <section className="cf-card rounded-2xl p-5 md:p-7">
        <form onSubmit={inspect} className="flex flex-col gap-3 sm:flex-row">
          <label className="min-w-0 flex-1">
            <span className="mb-2 block text-xs font-medium">YouTube video link</span>
            <input
              autoComplete="url"
              value={url}
              onChange={(event) => setUrl(event.target.value)}
              className="cf-input"
              placeholder="https://www.youtube.com/watch?v=..."
            />
          </label>
          <Button
            type="submit"
            disabled={loading || !url.trim()}
            className="mt-auto h-[42px] text-xs"
          >
            {loading ? (
              <LoaderCircle className="animate-spin" size={15} />
            ) : (
              <ArrowRight size={15} />
            )}{" "}
            {loading ? "Checking video…" : "Fetch video details"}
          </Button>
        </form>
        {error && (
          <p
            role="alert"
            className="mt-3 rounded-lg border border-red-500/20 bg-red-500/10 p-3 text-xs text-red-500"
          >
            {error}
          </p>
        )}
        {metadata && (
          <div className="mt-5 flex flex-col gap-4 rounded-xl border border-[var(--border)] bg-[var(--surface-raised)] p-3 sm:flex-row">
            <div className="relative aspect-video w-full overflow-hidden rounded-lg bg-black sm:w-[220px] sm:shrink-0">
              {metadata.thumbnail_url && (
                <Image
                  src={metadata.thumbnail_url}
                  alt="Video thumbnail"
                  fill
                  sizes="(max-width: 640px) 100vw, 220px"
                  unoptimized
                  className="object-cover"
                />
              )}
            </div>
            <div className="min-w-0 flex-1 py-1">
              <h2 className="line-clamp-2 text-sm font-medium">{metadata.title}</h2>
              <p className="cf-muted mt-1 text-xs">
                {metadata.channel} · {formatDuration(metadata.duration_seconds)}
              </p>
              <div className="mt-4 flex flex-wrap gap-1.5">
                {metadata.available_heights.map((height) => (
                  <span key={height} className="cf-tag">
                    {height}p
                  </span>
                ))}
                {metadata.hdr_available && (
                  <span className="cf-tag border-[var(--accent)]/20 text-[var(--accent)]">
                    HDR source
                  </span>
                )}
              </div>
              <p className="cf-subtle mt-2 text-[10px]">
                Available source formats:{" "}
                {metadata.formats
                  .slice(0, 8)
                  .map(
                    (format) =>
                      `${format.width ?? "?"}×${format.height} ${format.extension}${format.hdr ? " HDR" : ""}`,
                  )
                  .join(" · ") || "No video formats reported"}
              </p>
            </div>
          </div>
        )}
      </section>

      <section className="cf-card mt-5 rounded-2xl p-5 md:p-7" aria-labelledby="options-heading">
        <div className="flex items-center justify-between">
          <div>
            <h2 id="options-heading" className="text-base font-medium">
              Clip settings
            </h2>
            <p className="cf-muted mt-1 text-xs">
              You can adjust selections and timestamps before generation.
            </p>
          </div>
          <span className="cf-tag">STEP 2 OF 2</span>
        </div>
        <div className="mt-6 grid gap-x-6 gap-y-5 md:grid-cols-2">
          <label className="block">
            <span className="mb-1.5 block text-xs font-medium">Clip length</span>
            <select
              className="cf-input"
              value={customSelected ? "custom" : options.clip_length_seconds}
              onChange={(event) => {
                if (event.target.value === "custom") setCustomSelected(true);
                else {
                  setCustomSelected(false);
                  update("clip_length_seconds", Number(event.target.value));
                }
              }}
            >
              <option value={15}>15 seconds</option>
              <option value={30}>30 seconds</option>
              <option value={45}>45 seconds</option>
              <option value={60}>60 seconds</option>
              <option value={90}>90 seconds</option>
              <option value="custom">Custom length</option>
            </select>
            {customSelected && (
              <span className="mt-2 flex items-center gap-2">
                <input
                  aria-label="Custom clip length in seconds"
                  type="number"
                  min={5}
                  max={180}
                  value={customLength}
                  onChange={(event) =>
                    setCustomLength(Math.min(180, Math.max(5, Number(event.target.value))))
                  }
                  className="cf-input max-w-32"
                />
                <span className="cf-muted text-xs">seconds (5–180)</span>
              </span>
            )}
          </label>
          <label className="block">
            <span className="mb-1.5 block text-xs font-medium">Output quality</span>
            <select
              className="cf-input"
              value={options.quality}
              onChange={(event) =>
                update("quality", Number(event.target.value) as Options["quality"])
              }
            >
              <option value={720}>720p</option>
              <option value={1080}>1080p HD</option>
              <option value={1440}>1440p</option>
              <option value={2160}>4K · 2160p</option>
            </select>
            <span className="cf-muted mt-1.5 block text-[10px]">
              {metadata?.max_height
                ? `Source max ${metadata.max_height}p. Output is capped to available source quality.`
                : "Fetch video details to see source quality."}
            </span>
          </label>
          <label className="block">
            <span className="mb-1.5 block text-xs font-medium">Aspect ratio</span>
            <select
              className="cf-input"
              value={options.aspect_ratio}
              onChange={(event) =>
                update("aspect_ratio", event.target.value as Options["aspect_ratio"])
              }
            >
              <option value="9:16">9:16 · Vertical</option>
              <option value="1:1">1:1 · Square</option>
              <option value="4:5">4:5 · Portrait feed</option>
              <option value="16:9">16:9 · Landscape</option>
            </select>
          </label>
          <div className="block">
            <span className="mb-1.5 block text-xs font-medium">HDR</span>
            <label
              className={`cf-card-raised flex items-center gap-2.5 rounded-lg px-3 py-3 text-xs ${!metadata?.hdr_available ? "opacity-60" : ""}`}
            >
              <input
                type="checkbox"
                checked={options.hdr}
                disabled={!metadata?.hdr_available}
                onChange={(event) => update("hdr", event.target.checked)}
                className="accent-[var(--accent)]"
              />
              Preserve HDR when the source supports it
            </label>
            <span className="cf-muted mt-1.5 block text-[10px]">
              {metadata?.hdr_available
                ? "HDR formats are available for this source."
                : "Disabled because this source has no HDR format."}
            </span>
          </div>
          <div>
            <span className="mb-1.5 block text-xs font-medium">Captions</span>
            <label className="cf-card-raised flex items-center gap-2.5 rounded-lg px-3 py-3 text-xs">
              <input
                type="checkbox"
                checked={options.captions}
                onChange={(event) => update("captions", event.target.checked)}
                className="accent-[var(--accent)]"
              />
              Burn captions into the clip
            </label>
            {options.captions && (
              <div className="mt-2 grid grid-cols-2 gap-2">
                <select
                  aria-label="Caption style"
                  className="cf-input"
                  value={options.caption_style}
                  onChange={(event) =>
                    update("caption_style", event.target.value as Options["caption_style"])
                  }
                >
                  <option value="word_highlight">Bold word highlight</option>
                  <option value="minimal">Minimal</option>
                  <option value="karaoke">Karaoke</option>
                </select>
                <select
                  aria-label="Caption position"
                  className="cf-input"
                  value={options.caption_position}
                  onChange={(event) =>
                    update("caption_position", event.target.value as Options["caption_position"])
                  }
                >
                  <option value="top">Top</option>
                  <option value="center">Center</option>
                  <option value="bottom">Bottom</option>
                </select>
                <select
                  aria-label="Caption font"
                  className="cf-input"
                  value={options.caption_font}
                  onChange={(event) => update("caption_font", event.target.value)}
                >
                  <option>DejaVu Sans</option>
                  <option>Liberation Sans</option>
                  <option>Arial</option>
                </select>
                <input
                  aria-label="Caption color"
                  type="color"
                  value={options.caption_color}
                  onChange={(event) => update("caption_color", event.target.value)}
                  className="cf-input h-[42px] p-1.5"
                />
              </div>
            )}
          </div>
          <div>
            <span className="mb-1.5 block text-xs font-medium">Framing and language</span>
            <label className="cf-card-raised flex items-center gap-2.5 rounded-lg px-3 py-3 text-xs">
              <input
                type="checkbox"
                checked={options.auto_reframe}
                onChange={(event) => update("auto_reframe", event.target.checked)}
                className="accent-[var(--accent)]"
              />
              Auto reframe around the visible speaker
            </label>
            <label className="cf-card-raised mt-2 flex items-center gap-2.5 rounded-lg px-3 py-3 text-xs">
              <input
                type="checkbox"
                checked={options.background_blur}
                onChange={(event) => update("background_blur", event.target.checked)}
                className="accent-[var(--accent)]"
              />
              Use a blurred background for non-vertical clips
            </label>
            <label className="mt-2 block">
              <span className="sr-only">Caption language override</span>
              <input
                value={options.language_override}
                onChange={(event) => update("language_override", event.target.value)}
                className="cf-input"
                placeholder="Caption language override (auto-detect by default)"
              />
            </label>
            <p className="cf-subtle mt-1 text-[10px]">
              Word timestamps and pauses are analyzed. Face tracking centers visible faces when
              available.
            </p>
          </div>
          <label className="block">
            <span className="mb-1.5 flex justify-between text-xs font-medium">
              <span>Maximum suggestions</span>
              <span className="cf-muted">{options.max_clips}</span>
            </span>
            <input
              aria-label="Maximum number of clips"
              type="range"
              min={1}
              max={20}
              value={options.max_clips}
              onChange={(event) => update("max_clips", Number(event.target.value))}
              className="mt-2 w-full accent-[var(--accent)]"
            />
            <span className="cf-muted mt-1 block text-[10px]">Up to 20 ranked moments</span>
          </label>
          <label className="block">
            <span className="mb-1.5 block text-xs font-medium">
              Niche or tone hint <span className="cf-subtle font-normal">(optional)</span>
            </span>
            <input
              maxLength={500}
              value={options.niche_hint}
              onChange={(event) => update("niche_hint", event.target.value)}
              className="cf-input"
              placeholder="e.g. practical, warm, beginner-friendly"
            />
          </label>
        </div>

        <div className="cf-alert mt-6 flex items-start gap-3 border-amber-500/20 bg-amber-500/[0.06] text-xs leading-5">
          <ShieldAlert className="mt-0.5 shrink-0 text-amber-500" size={17} />
          <div>
            <strong className="font-medium">Copyright and YouTube Terms of Service</strong>
            <p className="cf-muted mt-1">
              Only process videos you own or have permission to use. You are responsible for
              ensuring your use follows copyright law and YouTube’s Terms of Service.
            </p>
          </div>
        </div>
        <label className="mt-4 flex cursor-pointer items-start gap-3 text-xs leading-5">
          <Checkbox
            checked={consent}
            onCheckedChange={(checked) => setConsent(checked === true)}
            aria-label="I own this video or have permission to use it"
            className="mt-0.5"
          />
          <span>
            I own this video or have permission to use it.{" "}
            <span className="text-red-500">Required</span>
          </span>
        </label>
        <div className="mt-6 flex flex-col-reverse justify-between gap-3 border-t border-[var(--border)] pt-5 sm:flex-row sm:items-center">
          <p className="cf-muted flex items-center gap-2 text-[10px]">
            <Check size={14} className="text-[var(--accent)]" />
            Nothing is rendered until you choose your clips.
          </p>
          <Button
            onClick={() => void create()}
            disabled={!metadata || !consent || creating}
            className="text-xs"
          >
            {creating ? (
              <LoaderCircle className="animate-spin" size={15} />
            ) : (
              <ArrowRight size={15} />
            )}{" "}
            {creating ? "Adding to queue…" : "Analyze this video"}
          </Button>
        </div>
      </section>
    </AppShell>
  );
}
