// Eight in the morning: 20 keepers send the same request at the same moment, and one visitor asks for GET /health
// right behind them. How long does the visitor wait? Hivelog must be running on port 3000.
//
//   node morning.js GET /hives/3
//   node morning.js POST /login '{"email":"ravi@hivelog.example","password":"waggle-dance-7"}'
const http = require("node:http");

const [method, path, body] = process.argv.slice(2);

// One request from one phone; the promise gives its status. Every phone gets an address of its own (127.0.0.1,
// 127.0.0.2 and so on all belong to this machine), so the limit of five logins for one address is not in the way.
function send(phone, method, path, body) {
  return new Promise((resolve, reject) => {
    const headers = body ? { "Content-Type": "application/json" } : {};
    const options = { host: "127.0.0.1", port: 3000, localAddress: `127.0.0.${phone}`, agent: false, method, path, headers };
    const req = http.request(options, (res) => {
      res.resume();
      res.on("end", () => resolve(res.statusCode));
    });
    req.on("error", reject);
    req.end(body);
  });
}

async function main() {
  const phones = Array.from({ length: 20 }, (_, i) => i + 1);
  // First a round that is not measured: Hivelog opens its connections to Postgres now.
  await Promise.all(phones.map((phone) => send(phone, "GET", "/health")));

  const start = performance.now();
  let answers = 0;
  async function timed(request) {
    const status = await request;
    answers += 1;
    return { status, number: answers, ms: Math.round(performance.now() - start) };
  }

  const crowd = phones.map((phone) => timed(send(phone, method, path, body)));
  const visitor = await timed(send(21, "GET", "/health"));
  const all = await Promise.all(crowd);

  const statuses = [...new Set(all.map((answer) => answer.status))].join(" and ");
  const last = Math.max(...all.map((answer) => answer.ms));
  console.log(`20 x ${method} ${path}: ${statuses}, the last answer after ${last} ms`);
  console.log(`GET /health: ${visitor.status} after ${visitor.ms} ms, answer number ${visitor.number} of 21`);
}

main();
