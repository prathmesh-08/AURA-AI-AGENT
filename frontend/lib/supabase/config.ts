export type SupabasePublicConfig = {
  url: string;
  publishableKey: string;
};

export function getSupabasePublicConfig(
  env?: Record<string, string | undefined>
): SupabasePublicConfig | null {
  const url = (
    env
      ? env.NEXT_PUBLIC_SUPABASE_URL
      : process.env.NEXT_PUBLIC_SUPABASE_URL
  )?.trim();
  const publishableKey =
    (
      env
        ? env.NEXT_PUBLIC_SUPABASE_ANON_KEY
        : process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY
    )?.trim() ||
    (
      env
        ? env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY
        : process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY
    )?.trim();

  if (!url || !publishableKey) {
    return null;
  }

  return {
    url,
    publishableKey,
  };
}
