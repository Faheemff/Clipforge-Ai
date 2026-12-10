"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  CalendarDays,
  CircleAlert,
  Clock3,
  LoaderCircle,
  MessageCircle,
  Play,
  Video,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { apiRequest, readableError } from "@/lib/api";

type Suggestion = {
  date: string;
  format: string;
  title: string;
  hook: string;
  outline: string[];
  best_time: string;
};
type Plan = { date: string; suggestions: Suggestion[]; run_id: string | null };

export default function CalendarPage() {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    apiRequest<Plan>("/agents/today")
      .then(setPlan)
      .catch((reason) => setError(readableError(reason)))
      .finally(() => setLoading(false));
  }, []);

  return (
    <AppShell>
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="cf-eyebrow">PUBLISH WITH INTENTION</p>
          <h1 className="mt-2 text-[28px] font-medium tracking-[-.04em]">Content calendar</h1>
          <p className="cf-muted mt-1 text-xs">
            A daily seven day plan grounded in your channel profile.
          </p>
        </div>
        <Link
          href="/agents"
          className="cf-secondary flex w-fit items-center gap-2 rounded-lg px-3.5 py-2.5 text-xs"
        >
          <Play size={13} />
          Open AI agents
        </Link>
      </div>
      {error && (
        <p role="alert" className="cf-alert mt-5 flex items-center gap-2 text-xs text-red-500">
          <CircleAlert size={15} />
          {error}
        </p>
      )}
      {loading ? (
        <div className="cf-card mt-6 flex items-center gap-2 rounded-xl p-6 text-xs">
          <LoaderCircle size={15} className="animate-spin" />
          Preparing today’s suggestions…
        </div>
      ) : (
        plan && (
          <>
            <div className="cf-card mt-6 flex flex-wrap items-center justify-between gap-4 rounded-2xl p-5">
              <div className="flex items-center gap-3">
                <span className="cf-brand-icon">
                  <CalendarDays size={18} />
                </span>
                <div>
                  <p className="cf-eyebrow">
                    TODAY ·{" "}
                    {new Date(`${plan.date}T12:00:00`).toLocaleDateString(undefined, {
                      weekday: "long",
                      month: "long",
                      day: "numeric",
                    })}
                  </p>
                  <p className="cf-muted mt-1 text-xs">
                    The complete plan is ready below. Posting times are a starting point; compare
                    them with your audience analytics.
                  </p>
                </div>
              </div>
              <span className="cf-tag">{plan.suggestions.length} ideas</span>
            </div>
            <section
              className="mt-5 grid gap-3 md:grid-cols-2 xl:grid-cols-3"
              aria-label="Today’s suggested content"
            >
              {plan.suggestions.map((item, index) => (
                <article
                  key={`${item.date}-${index}`}
                  className="cf-card flex flex-col rounded-2xl p-4"
                >
                  <div className="flex items-start justify-between gap-3">
                    <span className="cf-tag inline-flex items-center gap-1.5">
                      {item.format.toLowerCase().includes("community") ? (
                        <MessageCircle size={11} />
                      ) : (
                        <Video size={11} />
                      )}
                      {item.format}
                    </span>
                    <span className="cf-subtle text-[10px]">
                      {new Date(`${item.date}T12:00:00`).toLocaleDateString(undefined, {
                        weekday: "short",
                        month: "short",
                        day: "numeric",
                      })}
                    </span>
                  </div>
                  <h2 className="mt-4 text-sm font-medium leading-5">{item.title}</h2>
                  <p className="cf-muted mt-2 text-xs leading-5">“{item.hook}”</p>
                  <ul className="cf-muted mt-3 list-inside list-disc space-y-1 text-[10px] leading-4">
                    {item.outline.map((line) => (
                      <li key={line}>{line}</li>
                    ))}
                  </ul>
                  <p className="cf-subtle mt-auto flex items-center gap-1.5 pt-5 text-[10px]">
                    <Clock3 size={11} />
                    Suggested time: {item.best_time}
                  </p>
                </article>
              ))}
            </section>
            <p className="cf-subtle mt-5 text-[10px]">
              Plan run ID: {plan.run_id ?? "not recorded"} · Open the agent history to review the
              tool steps.
            </p>
          </>
        )
      )}
    </AppShell>
  );
}
