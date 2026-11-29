// Signed tokens: "<payload>.<signature>", both in base64url. The payload says who (sub), their role and when it
// expires (exp, in seconds since 1970); the signature is an HMAC of the payload with a secret only the server knows.
// Anyone can read a token; only the server can make one that verifies.
const crypto = require("node:crypto");

const SECRET = process.env.HIVELOG_SECRET || "dev-only-secret-change-me";
const HOURS = 8;

function signature(payload) {
  return crypto.createHmac("sha256", SECRET).update(payload).digest("base64url");
}

function sign({ sub, role }) {
  const exp = Math.floor(Date.now() / 1000) + HOURS * 3600;
  const payload = Buffer.from(JSON.stringify({ sub, role, exp })).toString("base64url");
  return `${payload}.${signature(payload)}`;
}

// The token's claims ({ sub, role, exp }) when it is genuine and not expired; null otherwise.
function verify(token) {
  const [payload, sig] = String(token).split(".");
  if (!payload || !sig) return null;
  const expected = Buffer.from(signature(payload));
  const given = Buffer.from(sig);
  if (given.length !== expected.length || !crypto.timingSafeEqual(given, expected)) return null;
  let claims;
  try {
    claims = JSON.parse(Buffer.from(payload, "base64url").toString("utf8"));
  } catch {
    return null;
  }
  if (typeof claims.exp !== "number" || claims.exp < Date.now() / 1000) return null;
  return claims;
}

module.exports = { sign, verify };
