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

// TODO (task login_token): POST /login. A body that does not fit LoginInput gets 400. An email that no keeper has and a
//   wrong password get the same answer, 401 {"error":"wrong email or password"}, after the same work: the password is
//   verified in both cases, with DUMMY_HASH when there is no keeper. The right password gets 200 and {"token":"..."}, a
//   signed token with the keeper's id as sub, and the role.

module.exports = router;
