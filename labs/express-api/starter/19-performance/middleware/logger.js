// Gives every request an id, sends it back in X-Request-Id, and logs one JSON line when the response is sent.
const crypto = require("node:crypto");
const log = require("../log");

function logger(req, res, next) {
  const start = performance.now();
  // Keep an id the caller sent (a proxy or another service), if it looks sane; otherwise make a new one.
  const incoming = req.get("x-request-id");
  req.id = incoming && /^[A-Za-z0-9-]{8,64}$/.test(incoming) ? incoming : crypto.randomUUID();
  res.set("X-Request-Id", req.id);
  req.log = log.child({ reqId: req.id });
  res.on("finish", () => {
    req.log.info(
      { method: req.method, url: req.originalUrl, status: res.statusCode, ms: Number((performance.now() - start).toFixed(1)) },
      "request",
    );
  });
  next();
}

module.exports = logger;
