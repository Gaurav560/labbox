// Passwords are never stored. Only a scrypt hash is: "scrypt$<salt in hex>$<hash in hex>".
const crypto = require("node:crypto");
const { promisify } = require("node:util");

const scrypt = promisify(crypto.scrypt);

// The hash of a long random password that was thrown away: it belongs to nobody. Login compares with it when no
// keeper has the email, so an unknown email costs the same slow work as a known one.
const DUMMY_HASH = "scrypt$05710507ed5c72edbb1d46afa19d19a6$abbe036ed5111db706d66364eb2e816b4bb9a8457606db2f90c55265265c9087";

// A new hash for a password, with a fresh random salt (used when a keeper sets a password).
async function hashPassword(password) {
  const salt = crypto.randomBytes(16);
  const hash = await scrypt(password, salt, 32);
  return `scrypt$${salt.toString("hex")}$${hash.toString("hex")}`;
}

// Does this password match the stored hash? Hash it again with the same salt and compare.
// TODO (task unblock_loop): all tests pass, and yet everybody else waits while this function works: one line of it
//   holds the event loop. Let that work be done outside the event loop. The answers must stay the same.
async function verifyPassword(password, stored) {
  const [kind, saltHex, hashHex] = String(stored).split("$");
  if (kind !== "scrypt" || !saltHex || !hashHex) return false;
  const expected = Buffer.from(hashHex, "hex");
  const actual = crypto.scryptSync(password, Buffer.from(saltHex, "hex"), expected.length);
  // timingSafeEqual takes the same time however many bytes match, so the time gives nothing away.
  return crypto.timingSafeEqual(actual, expected);
}

module.exports = { DUMMY_HASH, hashPassword, verifyPassword };
