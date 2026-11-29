// Hivelog written by hand with Node's own http module, no Express: run it with  node raw-server.js
const http = require("node:http");
const { hives } = require("./data");

function handler(req, res) {
  console.log(req.method, req.url);

  if (req.method === "GET" && req.url === "/") {
    res.writeHead(200, { "Content-Type": "text/plain; charset=utf-8" });
    res.end("Hivelog, written by hand. Try /hives");
    return;
  }

  if (req.url === "/hives") {
    if (req.method !== "GET") {
      res.writeHead(405, { "Content-Type": "application/json", Allow: "GET" });
      res.end(JSON.stringify({ error: "method not allowed" }));
      return;
    }
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(JSON.stringify(hives));
    return;
  }

  res.writeHead(404, { "Content-Type": "application/json" });
  res.end(JSON.stringify({ error: "not found" }));
}

module.exports = handler;

// Only start a server when this file is run directly (node raw-server.js), not when the checks load it.
if (require.main === module) {
  http.createServer(handler).listen(3000, () => console.log("Hand-written Hivelog on http://localhost:3000"));
}
