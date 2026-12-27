"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Loader2, ShieldCheck, Sparkles } from "lucide-react";
import { createSupabaseBrowserClient } from "@/lib/supabase/client";
import { getSupabasePublicConfig } from "@/lib/supabase/config";

export default function SignupPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    queueMicrotask(() => {
      if (!getSupabasePublicConfig()) {
        setError(
          "Supabase authentication is not configured. Set NEXT_PUBLIC_SUPABASE_URL and a public Supabase key in frontend/.env.local."
        );
      }
    });
  }, []);

  async function handleSignup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setError("");
    setMessage("");

    try {
      const supabase = createSupabaseBrowserClient();
      const { data, error: signUpError } =
        await supabase.auth.signUp({
          email,
          password,
          options: {
            emailRedirectTo: `${window.location.origin}/auth/callback`,
          },
        });

      if (signUpError) throw signUpError;

      if (data.session) {
        router.replace("/");
        router.refresh();
      } else {
        setMessage(
          "Check your email to confirm your account before signing in."
        );
      }
    } catch (caughtError) {
      setError(
        caughtError instanceof Error
          ? caughtError.message
          : "Unable to create account."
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
          <span>CREATE YOUR WORKSPACE</span>
          <h1>Sign up for AURA</h1>
          <p>Use your account to manage chat, tasks, email and calendar.</p>
        </div>

        <form className="auth-form" onSubmit={handleSignup}>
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
              placeholder="At least 6 characters"
              autoComplete="new-password"
              minLength={6}
              required
            />
          </label>

          {error && <div className="auth-error">{error}</div>}
          {message && <div className="auth-success">{message}</div>}

          <button type="submit" disabled={loading}>
            {loading ? (
              <Loader2 size={17} className="spin" />
            ) : (
              <ShieldCheck size={17} />
            )}
            Create account
            <ArrowRight size={16} />
          </button>
        </form>

        <p className="auth-switch">
          Already have an account? <Link href="/login">Sign in</Link>
        </p>
      </section>
    </main>
  );
}
