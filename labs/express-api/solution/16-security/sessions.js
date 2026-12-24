// For practice, and not a part of Hivelog: keepers stay signed in with a cookie and a session, not with a token.
// Start it in place of Hivelog with  node sessions.js  (port 3200). With  node sessions.js --check-origin  it also
// refuses what other websites send.
const crypto = require("node:crypto");
const express = require("express");
const pool = require("./db");
const { DUMMY_HASH, verifyPassword } = require("./auth/passwords");

const PORT = 3200;
const sessions = new Map(); // session id -> keeper. A real server keeps them in Postgres or Redis.
const app = express();
app.use(express.urlencoded()); // reads what an HTML form sends: email=...&password=...

// A browser names the website that a request comes from. Only our own pages may change anything here.
function ownPagesOnly(req, res, next) {
  const site = req.get("Sec-Fetch-Site"); // today's browsers: same-origin, same-site, cross-site or none
  const origin = req.get("Origin"); // older ones: the address of the website
  const ours = site ? ["same-origin", "none"].includes(site) : !origin || origin === `http://${req.get("Host")}`;
  if (req.method !== "GET" && !ours) {
    return res.status(403).json({ error: "this request comes from another website" });
  }
  next();
}
if (process.argv.includes("--check-origin")) app.use(ownPagesOnly);

// Who is it? The cookie holds only the session's id; everything else stays on the server.
app.use((req, res, next) => {
  req.sid = req.get("Cookie")?.match(/(?:^|; )sid=([^;]+)/)?.[1];
  req.keeper = sessions.get(req.sid);
  next();
});

app.post("/login", async (req, res) => {
  const { email = "", password = "" } = req.body ?? {};
  const { rows } = await pool.query("SELECT name, email, password_hash FROM keepers WHERE email = $1", [email]);
  const matches = await verifyPassword(password, rows[0]?.password_hash ?? DUMMY_HASH);
  if (!rows[0] || !matches) return res.status(401).json({ error: "wrong email or password" });
  const sid = crypto.randomBytes(32).toString("base64url"); // a new one at every login, and impossible to guess
  sessions.set(sid, { name: rows[0].name, email: rows[0].email });
  res.cookie("sid", sid, { httpOnly: true, sameSite: "lax", maxAge: 8 * 60 * 60 * 1000 }); // and secure: true with HTTPS
  res.json({ signedIn: rows[0].name });
});

app.post("/logout", (req, res) => {
  sessions.delete(req.sid);
  res.clearCookie("sid").status(204).end();
});

app.use("/me", (req, res, next) => {
  if (!req.keeper) return res.status(401).json({ error: "sign in first" });
  next();
});
app.get("/me", (req, res) => res.json(req.keeper));
app.post("/me/email", (req, res) => {
  req.keeper.email = req.body?.email;
  res.json(req.keeper);
});

app.listen(PORT, (error) => {
  if (error) throw error; // for example, the port is taken: another practice server still runs
  console.log(`Practice server listening on http://localhost:${PORT}`);
});
