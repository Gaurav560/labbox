// Passwords are never stored. Only a scrypt hash is: "scrypt$<salt in hex>$<hash in hex>".
const crypto = require("node:crypto");
const { promisify } = require("node:util");

const scrypt = promisify(crypto.scrypt);

// A new hash for a password, with a fresh random salt (used when a keeper sets a password).
async function hashPassword(password) {
  const salt = crypto.randomBytes(16);
  const hash = await scrypt(password, salt, 32);
  return `scrypt$${salt.toString("hex")}$${hash.toString("hex")}`;
}

// Does this password match the stored hash? Hash it again with the same salt and compare.
// TODO (task unblock_loop): someone "simplified" this to crypto.scryptSync. It gives the same answer, and while it
//   works (about 30 ms) the whole server stops: no other request is answered. Go back to the asynchronous scrypt
//   above (await scrypt(...)), which does the work outside the event loop.
async function verifyPassword(password, stored) {
  const [kind, saltHex, hashHex] = String(stored).split("$");
  if (kind !== "scrypt" || !saltHex || !hashHex) return false;
  const expected = Buffer.from(hashHex, "hex");
  const actual = crypto.scryptSync(password, Buffer.from(saltHex, "hex"), expected.length);
  // timingSafeEqual takes the same time however many bytes match, so the time gives nothing away.
  return crypto.timingSafeEqual(actual, expected);
}

module.exports = { hashPassword, verifyPassword };
