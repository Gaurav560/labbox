// Logs one JSON line when the response is sent.
const log = require("../log");

// TODO (task request_id): give every request an id. Keep the X-Request-Id header the caller sent when it is 8 to 64
//   letters, digits and dashes; otherwise make one with crypto.randomUUID() (require("node:crypto")). Put it in
//   req.id, send it back in the X-Request-Id response header, and set req.log = log.child({ reqId: req.id }) so every
//   line about this request carries it. Then, in app.js's error handler, add requestId: req.id to the 500 body.
function logger(req, res, next) {
  const start = performance.now();
  req.log = log;
  res.on("finish", () => {
    req.log.info(
      { method: req.method, url: req.originalUrl, status: res.statusCode, ms: Number((performance.now() - start).toFixed(1)) },
      "request",
    );
  });
  next();
}

module.exports = logger;
