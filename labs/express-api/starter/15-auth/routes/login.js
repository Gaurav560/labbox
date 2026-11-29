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

// TODO (task login_token): POST /login checks the body with LoginInput (400 when it does not fit), finds the keeper
//   by email (SELECT id, role, password_hash FROM keepers WHERE email = $1), and checks the password with
//   verifyPassword. Wrong email or wrong password: the same 401 {"error":"wrong email or password"}. Right: 200
//   {"token": sign({ sub: keeper.id, role: keeper.role })}.

module.exports = router;
