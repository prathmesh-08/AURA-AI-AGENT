import { describe, expect, it } from "vitest";
import { getSupabasePublicConfig } from "./config";

describe("Supabase public configuration", () => {
  it("returns null when URL and public key are missing", () => {
    expect(getSupabasePublicConfig({})).toBeNull();
  });

  it("returns null when the URL is missing", () => {
    expect(
      getSupabasePublicConfig({
        NEXT_PUBLIC_SUPABASE_ANON_KEY: "public-key",
      })
    ).toBeNull();
  });

  it("returns null when the public key is missing", () => {
    expect(
      getSupabasePublicConfig({
        NEXT_PUBLIC_SUPABASE_URL: "https://project.supabase.co",
      })
    ).toBeNull();
  });

  it("accepts the anon key or publishable key", () => {
    expect(
      getSupabasePublicConfig({
        NEXT_PUBLIC_SUPABASE_URL: "https://project.supabase.co",
        NEXT_PUBLIC_SUPABASE_ANON_KEY: "anon-key",
      })
    ).toEqual({
      url: "https://project.supabase.co",
      publishableKey: "anon-key",
    });

    expect(
      getSupabasePublicConfig({
        NEXT_PUBLIC_SUPABASE_URL: "https://project.supabase.co",
        NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY: "publishable-key",
      })
    ).toEqual({
      url: "https://project.supabase.co",
      publishableKey: "publishable-key",
    });
  });

  it("reads statically referenced process environment variables by default", () => {
    const originalUrl = process.env.NEXT_PUBLIC_SUPABASE_URL;
    const originalAnonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
    const originalPublishableKey =
      process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;

    process.env.NEXT_PUBLIC_SUPABASE_URL =
      "https://process-env.supabase.co";
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY = "process-anon-key";
    delete process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;

    try {
      expect(getSupabasePublicConfig()).toEqual({
        url: "https://process-env.supabase.co",
        publishableKey: "process-anon-key",
      });
    } finally {
      if (originalUrl === undefined) {
        delete process.env.NEXT_PUBLIC_SUPABASE_URL;
      } else {
        process.env.NEXT_PUBLIC_SUPABASE_URL = originalUrl;
      }

      if (originalAnonKey === undefined) {
        delete process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
      } else {
        process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY = originalAnonKey;
      }

      if (originalPublishableKey === undefined) {
        delete process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
      } else {
        process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY =
          originalPublishableKey;
      }
    }
  });
});
