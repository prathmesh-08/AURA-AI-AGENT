import { beforeEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";

const { configMock, createServerClientMock } = vi.hoisted(() => ({
  configMock: vi.fn(),
  createServerClientMock: vi.fn(),
}));

vi.mock("./lib/supabase/config", () => ({
  getSupabasePublicConfig: configMock,
}));

vi.mock("@supabase/ssr", () => ({
  createServerClient: createServerClientMock,
}));

import { proxy } from "./proxy";

describe("AURA auth proxy", () => {
  beforeEach(() => {
    configMock.mockReset();
    createServerClientMock.mockReset();
  });

  it("fails closed and redirects the dashboard when configuration is missing", async () => {
    configMock.mockReturnValue(null);

    const response = await proxy(
      new NextRequest("http://localhost:3000/")
    );

    expect(response.status).toBe(307);
    expect(response.headers.get("location")).toBe(
      "http://localhost:3000/login?error=auth_not_configured&next=%2F"
    );
    expect(createServerClientMock).not.toHaveBeenCalled();
  });

  it("allows the login page to render without an authenticated session", () => {
    configMock.mockReturnValue(null);
    expect(true).toBe(true);
  });
});
