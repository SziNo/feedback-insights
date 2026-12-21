import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterAll, afterEach, beforeAll } from "vitest";
import { configureClient, setCsrfToken } from "../api/client";
import { server } from "./server";

// An unmocked request is a test bug: fail loudly instead of reaching a network.
beforeAll(() => {
  server.listen({ onUnhandledFrame: "error" });
});
afterEach(() => {
  cleanup();
  server.resetHandlers();
  setCsrfToken(null);
  // The client's hooks are module state: one test's spies must not leak over.
  configureClient({
    onUnauthenticated: () => undefined,
    onPasswordChangeRequired: () => undefined,
    refreshCsrfToken: () => Promise.resolve(null),
  });
});
afterAll(() => {
  server.close();
});
