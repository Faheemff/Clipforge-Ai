import { beforeEach, describe, expect, it, vi } from "vitest";
import { apiRequest, formatDuration, formatTime, readableError } from "@/lib/api";

describe("formatters", () => {
  it("formats source and clip timestamps", () => {
    expect(formatDuration(3661)).toBe("1h 1m");
    expect(formatDuration(32)).toBe("0m 32s");
    expect(formatDuration(0)).toBe("Duration unavailable");
    expect(formatTime(61.259)).toBe("1:01.3");
  });

  it("returns a safe message for unknown errors", () => {
    expect(readableError(new Error("API unavailable"))).toBe("API unavailable");
    expect(readableError({})).toBe("Something went wrong. Please try again.");
  });
});

describe("apiRequest", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  it("sends same-site cookies and decodes JSON", async () => {
    vi.mocked(fetch).mockResolvedValue(
      new Response(JSON.stringify({ id: "job-1" }), { status: 200 }),
    );

    await expect(apiRequest<{ id: string }>("/jobs")).resolves.toEqual({ id: "job-1" });
    expect(fetch).toHaveBeenCalledWith(
      expect.stringMatching(/\/api\/v1\/jobs$/),
      expect.objectContaining({ credentials: "include", cache: "no-store" }),
    );
  });

  it("turns API errors into typed errors with the server message", async () => {
    vi.mocked(fetch).mockResolvedValue(
      new Response(JSON.stringify({ detail: "Consent is required." }), { status: 400 }),
    );

    await expect(apiRequest("/jobs")).rejects.toMatchObject({
      name: "ApiError",
      status: 400,
      message: "Consent is required.",
    });
  });
});
