// Who is calling? requireAuth reads "Authorization: Bearer <token>"; requireRole checks what they may do.
const { verify } = require("./tokens");

// 401 Unauthorized: we do not know who you are (no token, a forged one, or an expired one).
function requireAuth(req, res, next) {
  const header = req.get("authorization") || "";
  const [scheme, token] = header.split(" ");
  const claims = scheme.toLowerCase() === "bearer" && token ? verify(token) : null;
  if (!claims) {
    return res.status(401).set("WWW-Authenticate", "Bearer").json({ error: "sign in first" });
  }
  req.keeper = { id: claims.sub, role: claims.role };
  next();
}

// 403 Forbidden: we know who you are, and you may not do this.
function requireRole(role) {
  return (req, res, next) => {
    if (req.keeper?.role !== role) {
      return res.status(403).json({ error: `this needs the role ${role}` });
    }
    next();
  };
}

module.exports = { requireAuth, requireRole };
