import { createBrowserClient } from "@supabase/ssr";
import { getSupabasePublicConfig } from "./config";

export function createSupabaseBrowserClient() {
  const config = getSupabasePublicConfig();

  if (!config) {
    throw new Error(
      "Supabase frontend configuration is missing."
    );
  }

  return createBrowserClient(
    config.url,
    config.publishableKey
  );
}
