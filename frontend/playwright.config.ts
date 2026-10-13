import { defineConfig } from "@playwright/test";

// Runs against the built container. Start it first: docker compose up -d --build
export default defineConfig({
  testDir: "./e2e",
  use: { baseURL: process.env.CT_HARNESS_URL ?? "http://127.0.0.1:8321" },
});
