"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Film, LoaderCircle, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { apiRequest, readableError } from "@/lib/api";

type SetupStatus = { setup_required: boolean };

export default function LoginPage() {
  const router = useRouter();
  const [setupRequired, setSetupRequired] = useState<boolean | null>(null);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    apiRequest<SetupStatus>("/auth/status")
      .then((status) => setSetupRequired(status.setup_required))
      .catch((reason: unknown) => setError(readableError(reason)));
  }, []);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      await apiRequest(setupRequired ? "/auth/setup" : "/auth/login", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
      router.replace("/");
    } catch (reason) {
      setError(readableError(reason));
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="cf-root grid min-h-screen place-items-center px-5 py-10">
      <div className="w-full max-w-[430px]">
        <div className="mb-7 flex items-center justify-center gap-2.5">
          <span className="cf-brand-icon">
            <Film size={18} />
          </span>
          <span className="text-[16px] font-semibold tracking-[-.04em]">
            clipforge<span className="text-[var(--accent)]">.</span>
          </span>
        </div>
        <section className="cf-card rounded-2xl p-6 md:p-8">
          <div className="mb-6 text-center">
            <div className="mx-auto grid size-11 place-items-center rounded-xl bg-[var(--surface-raised)] text-[var(--accent)]">
              <ShieldCheck size={21} />
            </div>
            <h1 className="mt-4 text-[22px] font-medium tracking-[-.04em]">
              {setupRequired ? "Set up your studio" : "Welcome back"}
            </h1>
            <p className="cf-muted mt-2 text-xs leading-5">
              {setupRequired
                ? "Create the single local account for this workspace."
                : "Sign in to continue to your local workspace."}
            </p>
          </div>
          {setupRequired === null && !error ? (
            <div className="cf-muted flex items-center justify-center gap-2 py-6 text-xs">
              <LoaderCircle className="animate-spin" size={15} />
              Connecting to ClipForge…
            </div>
          ) : (
            <form onSubmit={submit} className="space-y-4">
              <label className="block">
                <span className="mb-1.5 block text-xs font-medium">Username</span>
                <input
                  autoComplete="username"
                  required
                  minLength={3}
                  maxLength={80}
                  value={username}
                  onChange={(event) => setUsername(event.target.value)}
                  className="cf-input"
                  placeholder="Your username"
                />
              </label>
              <label className="block">
                <span className="mb-1.5 block text-xs font-medium">Password</span>
                <input
                  autoComplete={setupRequired ? "new-password" : "current-password"}
                  required
                  minLength={setupRequired ? 12 : 1}
                  maxLength={128}
                  type="password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  className="cf-input"
                  placeholder={setupRequired ? "At least 12 characters" : "Your password"}
                />
              </label>
              {error && (
                <p
                  className="rounded-lg border border-red-500/25 bg-red-500/10 p-3 text-xs text-red-500"
                  role="alert"
                >
                  {error}
                </p>
              )}
              <Button
                type="submit"
                disabled={loading || setupRequired === null}
                className="w-full py-3 text-sm"
              >
                {loading && <LoaderCircle className="animate-spin" size={15} />}
                {setupRequired ? "Create local account" : "Sign in"}
              </Button>
            </form>
          )}
          <div className="cf-alert mt-5 text-[10px] leading-5">
            <strong className="font-medium">Local and private.</strong> ClipForge binds its services
            to localhost. Keep this workspace password private.
          </div>
          <div className="mt-4 text-center">
            <p className="cf-subtle text-[10px] leading-5">
              Only process videos you own or have permission to use. Your responsibility includes
              copyright and YouTube Terms of Service.
            </p>
          </div>
        </section>
        <p className="cf-subtle mt-5 text-center text-[10px]">ClipForge AI · Local video studio</p>
      </div>
    </main>
  );
}
