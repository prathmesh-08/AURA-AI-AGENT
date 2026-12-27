import { beforeEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";

const { configMock, serverClientMock } = vi.hoisted(() => ({
  configMock: vi.fn(),
  serverClientMock: vi.fn(),
}));

vi.mock("@/lib/supabase/config", () => ({
  getSupabasePublicConfig: configMock,
}));

vi.mock("@/lib/supabase/server", () => ({
  createSupabaseServerClient: serverClientMock,
}));

import { GET } from "./route";

describe("auth callback route", () => {
  beforeEach(() => {
    configMock.mockReset();
    serverClientMock.mockReset();
  });

  it("redirects to login gracefully when configuration is missing", async () => {
    configMock.mockReturnValue(null);

    const response = await GET(
      new NextRequest(
        "http://localhost:3000/auth/callback?code=test"
      )
    );

    expect(response.status).toBe(307);
    expect(response.headers.get("location")).toBe(
      "http://localhost:3000/login?error=auth_not_configured"
    );
    expect(serverClientMock).not.toHaveBeenCalled();
  });

  it("redirects safely when no callback code is present", async () => {
    configMock.mockReturnValue({
      url: "https://project.supabase.co",
      publishableKey: "public-key",
    });

    const response = await GET(
      new NextRequest("http://localhost:3000/auth/callback")
    );

    expect(response.status).toBe(307);
    expect(response.headers.get("location")).toBe(
      "http://localhost:3000/login?error=auth_callback_failed"
    );
  });

  it("rejects callback exchange failure", async () => {
    configMock.mockReturnValue({
      url: "https://project.supabase.co",
      publishableKey: "public-key",
    });
    serverClientMock.mockResolvedValue({
      auth: {
        exchangeCodeForSession: vi.fn().mockResolvedValue({
          error: new Error("invalid code"),
        }),
      },
    });

    const response = await GET(
      new NextRequest(
        "http://localhost:3000/auth/callback?code=invalid"
      )
    );

    expect(response.status).toBe(307);
    expect(response.headers.get("location")).toBe(
      "http://localhost:3000/login?error=auth_callback_failed"
    );
  });

  it("allows only an internal callback next target", async () => {
    configMock.mockReturnValue({
      url: "https://project.supabase.co",
      publishableKey: "public-key",
    });
    serverClientMock.mockResolvedValue({
      auth: {
        exchangeCodeForSession: vi.fn().mockResolvedValue({
          error: null,
        }),
      },
    });

    const response = await GET(
      new NextRequest(
        "http://localhost:3000/auth/callback?code=valid&next=https%3A%2F%2Fevil.example"
      )
    );

    expect(response.headers.get("location")).toBe(
      "http://localhost:3000/"
    );
  });
});
