// Who is calling? requireAuth reads "Authorization: Bearer <token>"; requireRole checks what they may do.
const { verify } = require("./tokens");

// TODO (task require_role): requireAuth lets a request go on only when its Authorization header is the word Bearer and
//   a token that verify accepts, and then the routes after it find the caller in req.keeper, an object with id and
//   role. Anyone else gets 401 {"error":"sign in first"} with the header WWW-Authenticate: Bearer. (Now it lets
//   everybody through.)
function requireAuth(req, res, next) {
  next();
}

// TODO (task require_role): requireRole(role) makes a middleware for after requireAuth. A caller with that role goes
//   on; anyone else gets 403 {"error":"this needs the role <role>"}.
function requireRole(role) {
  return (req, res, next) => next();
}

module.exports = { requireAuth, requireRole };
