// Logs one JSON line when the response is sent.
const log = require("../log");

// TODO (task request_id): every request gets an id. A sane one that the caller sent in X-Request-Id (8 to 64 letters,
//   digits and dashes, nothing else) is kept; otherwise a new random one is made. The id is in req.id for the rest of
//   the code, in the X-Request-Id header of the answer, and in every log line about the request, as reqId. The 500 body
//   at the end of app.js names it too, as requestId.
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
