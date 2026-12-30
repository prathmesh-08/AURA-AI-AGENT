import { describe, expect, it } from "vitest";
import { getApiErrorMessage } from "./api-error";

describe("getApiErrorMessage", () => {
  it("prefers the safe nested error message", () => {
    expect(
      getApiErrorMessage({
        detail: "Request failed.",
        error: { message: "Could not fetch tasks." },
      }),
    ).toBe("Could not fetch tasks.");
  });

  it("supports existing detail responses", () => {
    expect(getApiErrorMessage({ detail: "Task not found." })).toBe(
      "Task not found.",
    );
  });

  it("uses a fallback instead of exposing unknown payload fields", () => {
    expect(
      getApiErrorMessage(
        { error: { message: "   " } },
        "Service unavailable.",
      ),
    ).toBe("Service unavailable.");
  });
});
