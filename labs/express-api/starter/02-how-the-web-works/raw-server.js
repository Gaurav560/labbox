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

  // TODO (task raw_server): when the method is GET and the path is /hives, answer 200 with the Content-Type
  //   application/json and the hives array as JSON text (JSON.stringify), then return.

  // TODO (task status_codes): any other method on /hives gets 405 with the header Allow: GET and the JSON
  //   {"error":"method not allowed"}. Every other path gets 404 with {"error":"not found"}. Until then, those
  //   requests never get an answer at all.
}

module.exports = handler;

// Only start a server when this file is run directly (node raw-server.js), not when the checks load it.
if (require.main === module) {
  http.createServer(handler).listen(3000, () => console.log("Hand-written Hivelog on http://localhost:3000"));
}
