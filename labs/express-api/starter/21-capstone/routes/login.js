// POST /login: an email and a password in, a signed token out.
const express = require("express");
const { z } = require("zod");
const pool = require("../db");
const { DUMMY_HASH, verifyPassword } = require("../auth/passwords");
const { sign } = require("../auth/tokens");

const router = express.Router();

const LoginInput = z.object({
  email: z.string().trim().toLowerCase().max(100),
  password: z.string().max(200),
});

router.post("/", async (req, res) => {
  const parsed = LoginInput.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: "send an email and a password" });
  }
  const { email, password } = parsed.data;
  const { rows } = await pool.query("SELECT id, role, password_hash FROM keepers WHERE email = $1", [email]);
  const keeper = rows[0];
  // A wrong email and a wrong password get the same answer after the same work, so neither the words nor the time
  // tell a stranger which emails exist.
  const matches = await verifyPassword(password, keeper?.password_hash ?? DUMMY_HASH);
  if (!keeper || !matches) {
    return res.status(401).json({ error: "wrong email or password" });
  }
  res.json({ token: sign({ sub: keeper.id, role: keeper.role }) });
});

module.exports = router;
