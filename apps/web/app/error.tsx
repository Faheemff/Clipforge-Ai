"use client";

import { useEffect } from "react";
import Link from "next/link";
import { CircleAlert, RotateCcw } from "lucide-react";

export default function ErrorPage({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error("ClipForge page error", error.digest);
  }, [error.digest]);
  return (
    <main className="cf-root grid min-h-screen place-items-center px-5 py-12">
      <section className="cf-card max-w-md rounded-2xl p-7 text-center">
        <CircleAlert className="mx-auto text-amber-500" size={25} />
        <h1 className="mt-4 text-lg font-medium">This page hit a problem</h1>
        <p className="cf-muted mt-2 text-xs leading-5">
          Your saved projects are unchanged. Reload this view or return to your workspace.
        </p>
        <div className="mt-5 flex justify-center gap-2">
          <button
            onClick={reset}
            className="cf-primary flex items-center gap-2 rounded-lg px-3.5 py-2.5 text-xs font-semibold"
          >
            <RotateCcw size={13} />
            Try again
          </button>
          <Link href="/" className="cf-secondary rounded-lg px-3.5 py-2.5 text-xs">
            Go to overview
          </Link>
        </div>
      </section>
    </main>
  );
}
