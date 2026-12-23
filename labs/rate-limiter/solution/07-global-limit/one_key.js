// One API key sending RATE lookups a second for 5 seconds.
// Run it with: k6 run --quiet -e KEY=some-key -e RATE=60 one_key.js
import http from "k6/http";
import exec from "k6/execution";
import { Counter } from "k6/metrics";

const ok = new Counter("answered_200");
const refused = new Counter("answered_429");
http.setResponseCallback(http.expectedStatuses(200, 429));

export const options = {
  scenarios: { one: { executor: "constant-arrival-rate", rate: Number(__ENV.RATE || 20), timeUnit: "1s", duration: "5s", preAllocatedVUs: 40 } },
  summaryTrendStats: ["med", "p(95)"],
};
export function setup() {
  if (http.get("http://lb:8080/health").status !== 200) {
    exec.test.abort("Pinpoint does not answer. Start it first: cd /workspace/07-global-limit && bash run.sh");
  }
}
export default function () {
  const r = http.get("http://lb:8080/pin/411001", { headers: { "X-API-Key": __ENV.KEY || "one-key" } });
  if (r.status === 200) ok.add(1);
  if (r.status === 429) refused.add(1);
}
