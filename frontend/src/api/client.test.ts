import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, api } from "./client";

afterEach(() => vi.unstubAllGlobals());

describe("typed API client", () => {
  it("surfaces backend detail when a request fails", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify({ detail: "MT5 is offline" }), {
        status: 503,
        headers: { "Content-Type": "application/json" },
      })),
    );

    await expect(api.mt5Health()).rejects.toMatchObject({
      name: "ApiError",
      message: "MT5 is offline",
      status: 503,
    } satisfies Partial<ApiError>);
  });

  it("reports a disconnected backend without fabricating response data", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => {
      throw new TypeError("Network unavailable");
    }));

    await expect(api.scannerStatus()).rejects.toMatchObject({
      name: "ApiError",
      message: "Could not reach the backend API.",
      status: 0,
    });
  });
});
