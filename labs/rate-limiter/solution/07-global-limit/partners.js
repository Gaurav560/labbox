// Ten partners, each sending 8 lookups a second (80 in all), for 5 seconds.
// Run it with: k6 run --quiet partners.js
import http from "k6/http";
import exec from "k6/execution";
import { Counter } from "k6/metrics";

const ok = new Counter("answered_200");
const refused = new Counter("answered_429");
http.setResponseCallback(http.expectedStatuses(200, 429));

export const options = {
  scenarios: { partners: { executor: "constant-arrival-rate", rate: 80, timeUnit: "1s", duration: "5s", preAllocatedVUs: 40 } },
  summaryTrendStats: ["med", "p(95)"],
};
export function setup() {
  if (http.get("http://lb:8080/health").status !== 200) {
    exec.test.abort("Pinpoint does not answer. Start it first: cd /workspace/07-global-limit && bash run.sh");
  }
  return { prefix: `partner-${Date.now()}` };
}
export default function (data) {
  const key = `${data.prefix}-${exec.scenario.iterationInTest % 10}`;  // ten keys, taking turns
  const r = http.get("http://lb:8080/pin/411001", { headers: { "X-API-Key": key } });
  if (r.status === 200) ok.add(1);
  if (r.status === 429) refused.add(1);
}
