// For practice, and not a part of Hivelog: a standard JSON Web Token (JWT), taken apart.
// Run it with  node jwt.js  and read the lesson next to what it prints.
const crypto = require("node:crypto");

const SECRET = "only-the-server-knows-this";
const encode = (object) => Buffer.from(JSON.stringify(object)).toString("base64url");
const decode = (part) => JSON.parse(Buffer.from(part, "base64url").toString("utf8"));
const hmac = (text) => crypto.createHmac("sha256", SECRET).update(text).digest("base64url");

// Three parts: a header that names the algorithm, the claims, and a signature over both.
function sign(claims) {
  const unsigned = `${encode({ alg: "HS256", typ: "JWT" })}.${encode(claims)}`;
  return `${unsigned}.${hmac(unsigned)}`;
}

// A mistake of some early libraries: the token itself says how it wants to be checked.
function trusting(token) {
  const [header, claims, signature] = token.split(".");
  const genuine = decode(header).alg === "none" || signature === hmac(`${header}.${claims}`);
  return genuine ? decode(claims) : null;
}

// The server says how: one algorithm, chosen here, whatever stands in the token.
// (=== keeps the example short. auth/tokens.js compares with timingSafeEqual, and so should you.)
function strict(token) {
  const [header, claims, signature] = token.split(".");
  const genuine = decode(header).alg === "HS256" && signature === hmac(`${header}.${claims}`);
  return genuine ? decode(claims) : null;
}

const real = sign({ sub: "2", role: "keeper" });
const forged = `${encode({ alg: "none", typ: "JWT" })}.${encode({ sub: "2", role: "admin" })}.`; // no secret needed

console.log("a real token   ", real);
console.log("its header     ", decode(real.split(".")[0]));
console.log("a forged token ", forged);
console.log("trusting says  ", trusting(forged));
console.log("strict says    ", strict(forged));
