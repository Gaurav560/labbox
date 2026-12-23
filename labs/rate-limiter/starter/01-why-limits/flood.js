// A flood and a polite partner at the same time, for 10 seconds.
// Run it with: k6 run --quiet flood.js
// The polite partner asks for 5 lookups a second; the flood asks for 400.
import http from "k6/http";
import exec from "k6/execution";
import { Counter, Trend } from "k6/metrics";

const politeMs = new Trend("polite_ms", true);
const politeOk = new Counter("polite_ok");
const floodOk = new Counter("flood_ok");
const flood429 = new Counter("flood_429");

export const options = {
  scenarios: {
    flood: { executor: "constant-arrival-rate", rate: 400, timeUnit: "1s", duration: "10s",
             preAllocatedVUs: 300, exec: "flood" },
    polite: { executor: "constant-arrival-rate", rate: 5, timeUnit: "1s", duration: "10s",
              preAllocatedVUs: 5, exec: "polite" },
  },
  summaryTrendStats: ["med", "p(95)", "max"],
};

const BASE = __ENV.BASE || "http://localhost:8001";

// Runs once, before the senders start: is Pinpoint there at all?
export function setup() {
  if (http.get(`${BASE}/health`).status !== 200) {
    exec.test.abort(`Pinpoint does not answer. Start it first: cd /workspace/01-why-limits && bash run.sh`);
  }
}

export function flood() {
  const r = http.get(`${BASE}/pin/411001`, { headers: { "X-API-Key": "flood" } });
  if (r.status === 200) floodOk.add(1);
  if (r.status === 429) flood429.add(1);
}

export function polite() {
  const r = http.get(`${BASE}/pin/560001`, { headers: { "X-API-Key": "polite" } });
  politeMs.add(r.timings.duration);
  if (r.status === 200) politeOk.add(1);
}
