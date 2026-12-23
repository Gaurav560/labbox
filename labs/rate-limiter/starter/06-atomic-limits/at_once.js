// Sends N requests for one API key at the same moment, from N senders, and counts the answers.
// Run it with: k6 run --quiet -e N=40 at_once.js
// A bulk lookup of 5 PIN codes instead of one lookup: add -e BULK=1
import http from "k6/http";
import exec from "k6/execution";
import { Counter } from "k6/metrics";

const ok = new Counter("answered_200");
const refused = new Counter("answered_429");
http.setResponseCallback(http.expectedStatuses(200, 429));

const N = Number(__ENV.N || 40);
export const options = {
  scenarios: { at_once: { executor: "shared-iterations", vus: N, iterations: N } },
  summaryTrendStats: ["med", "max"],
};
// setup() runs once, before the senders start, so all of them use the same new key.
export function setup() {
  if (http.get("http://lb:8080/health").status !== 200) {
    exec.test.abort("Pinpoint does not answer. Start it first: cd /workspace/06-atomic-limits && bash run.sh");
  }
  return { key: __ENV.KEY || `race-${Date.now()}` };
}

export default function (data) {
  const headers = { "X-API-Key": data.key, "Content-Type": "application/json" };
  const r = __ENV.BULK
    ? http.post("http://lb:8080/pin/bulk", JSON.stringify({ pins: ["411001", "560001", "110001", "600001", "700001"] }), { headers })
    : http.get("http://lb:8080/pin/411001", { headers });
  if (r.status === 200) ok.add(1);
  if (r.status === 429) refused.add(1);
}
