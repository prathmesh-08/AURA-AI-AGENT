"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Loader2, LockKeyhole, Sparkles } from "lucide-react";
import { createSupabaseBrowserClient } from "@/lib/supabase/client";
import { getSupabasePublicConfig } from "@/lib/supabase/config";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    queueMicrotask(() => {
      const authError =
        new URLSearchParams(window.location.search).get("error");

      if (authError === "auth_not_configured") {
        setError(
          "Supabase authentication is not configured. Set NEXT_PUBLIC_SUPABASE_URL and a public Supabase key in frontend/.env.local."
        );
      } else if (authError === "auth_callback_failed") {
        setError(
          "Email confirmation could not be completed. Request a new confirmation link and try again."
        );
      } else if (!getSupabasePublicConfig()) {
        setError(
          "Supabase authentication is not configured. Set NEXT_PUBLIC_SUPABASE_URL and a public Supabase key in frontend/.env.local."
        );
      }
    });
  }, []);

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setError("");

    try {
      const supabase = createSupabaseBrowserClient();
      const { error: signInError } =
        await supabase.auth.signInWithPassword({
          email,
          password,
        });

      if (signInError) throw signInError;

      const next =
        new URLSearchParams(window.location.search).get("next") || "/";
      router.replace(next);
      router.refresh();
    } catch (caughtError) {
      setError(
        caughtError instanceof Error
          ? caughtError.message
          : "Unable to sign in."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <div className="auth-brand">
          <span className="auth-brand-mark">
            <Sparkles size={22} />
          </span>
          <div>
            <strong>AURA<span>.</span></strong>
            <small>PERSONAL AI WORKSPACE</small>
          </div>
        </div>

        <div className="auth-heading">
          <span>WELCOME BACK</span>
          <h1>Sign in to AURA</h1>
          <p>Continue to your private AI workspace.</p>
        </div>

        <form className="auth-form" onSubmit={handleLogin}>
          <label>
            Email
            <input
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="you@example.com"
              autoComplete="email"
              required
            />
          </label>
          <label>
            Password
            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="Enter your password"
              autoComplete="current-password"
              required
            />
          </label>

          {error && <div className="auth-error">{error}</div>}

          <button type="submit" disabled={loading}>
            {loading ? (
              <Loader2 size={17} className="spin" />
            ) : (
              <LockKeyhole size={17} />
            )}
            Sign in
            <ArrowRight size={16} />
          </button>
        </form>

        <p className="auth-switch">
          New to AURA? <Link href="/signup">Create an account</Link>
        </p>
      </section>
    </main>
  );
}
