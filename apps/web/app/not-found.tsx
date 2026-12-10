import Link from "next/link";
import { Film } from "lucide-react";

export default function NotFoundPage() {
  return (
    <main className="cf-root grid min-h-screen place-items-center px-5 py-12">
      <section className="cf-card max-w-md rounded-2xl p-7 text-center">
        <span className="cf-brand-icon mx-auto">
          <Film size={18} />
        </span>
        <p className="cf-eyebrow mt-5">404 · NOT FOUND</p>
        <h1 className="mt-2 text-lg font-medium">We couldn’t find that page</h1>
        <p className="cf-muted mt-2 text-xs">
          The link may have expired or the page may have moved.
        </p>
        <Link
          href="/"
          className="cf-primary mt-5 inline-flex rounded-lg px-4 py-2.5 text-xs font-semibold"
        >
          Return to overview
        </Link>
      </section>
    </main>
  );
}
