// Who is calling? requireAuth reads "Authorization: Bearer <token>"; requireRole checks what they may do.
const { verify } = require("./tokens");

// TODO (task require_role): requireAuth reads the Authorization header ("Bearer <token>"), checks the token with
//   verify, and answers 401 {"error":"sign in first"} (with the header WWW-Authenticate: Bearer) when there is no
//   token, or it is forged or expired. Otherwise it puts { id: claims.sub, role: claims.role } in req.keeper and
//   calls next().
function requireAuth(req, res, next) {
  next();
}

// TODO (task require_role): requireRole(role) gives back a middleware that answers 403 {"error":"only an <role> may
//   do this"} when req.keeper.role is not that role, and calls next() when it is.
function requireRole(role) {
  return (req, res, next) => next();
}

module.exports = { requireAuth, requireRole };
