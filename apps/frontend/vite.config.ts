/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // The browser talks to one origin, as it will through the gateway (A9) and
    // CloudFront later: the session cookie (path /api, SameSite=Lax) and the
    // relative /api paths then work unchanged. The api runs in compose.
    proxy: {
      "/api": "http://127.0.0.1:8080",
    },
  },
  build: {
    // Source maps help a reviewer read a stack trace; the code is public anyway.
    sourcemap: true,
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    // Each test file starts with fresh mocks: no request handler leaks over.
    restoreMocks: true,
  },
});
