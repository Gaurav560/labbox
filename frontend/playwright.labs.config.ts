import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// Every chapter of every lab in the browser (e2e-labs/every-lab.spec.ts): hours, so it is not part of test:e2e.
export default defineConfig({ ...base, testDir: "e2e-labs", workers: Number(process.env.LABBOX_LABS_WORKERS ?? 1), fullyParallel: true,
  use: { ...base.use, trace: "off" } });
