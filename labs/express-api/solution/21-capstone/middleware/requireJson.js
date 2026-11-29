// A POST, PUT or PATCH must send JSON; anything else gets 415 before it reaches a route.
function requireJson(req, res, next) {
  if (["POST", "PUT", "PATCH"].includes(req.method) && !req.is("application/json")) {
    return res.status(415).json({ error: "send the body as JSON, with Content-Type: application/json" });
  }
  next();
}

module.exports = requireJson;
