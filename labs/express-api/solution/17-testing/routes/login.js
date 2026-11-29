// POST /login: an email and a password in, a signed token out.
const express = require("express");
const { z } = require("zod");
const pool = require("../db");
const { verifyPassword } = require("../auth/passwords");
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
  // One answer for a wrong email and a wrong password, so nobody can find out which emails exist.
  if (!keeper || !(await verifyPassword(password, keeper.password_hash))) {
    return res.status(401).json({ error: "wrong email or password" });
  }
  res.json({ token: sign({ sub: keeper.id, role: keeper.role }) });
});

module.exports = router;
