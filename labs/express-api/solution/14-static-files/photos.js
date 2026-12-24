// For practice, and not a part of Hivelog: a photo of a hive arrives as a file, not as JSON.
// Start it in place of Hivelog with  node photos.js  (port 3100).
const { randomUUID } = require("node:crypto");
const fs = require("node:fs/promises");
const path = require("node:path");
const express = require("express");

const PORT = 3100;
const UPLOADS = path.join(__dirname, "uploads"); // beside public/, not inside it
// The kinds that we take, with the bytes (in hex) that every file of this kind starts with.
const KINDS = [
  { ending: ".jpg", firstBytes: "ffd8ff" },
  { ending: ".png", firstBytes: "89504e470d0a1a0a" },
];
const app = express();

// express.json() makes an object of the body. express.raw() leaves the bytes as they came, in a Buffer.
const pictureBody = express.raw({ type: ["image/jpeg", "image/png"], limit: "5mb" });

app.post("/photos", pictureBody, async (req, res) => {
  if (!req.body) return res.status(415).json({ error: "send a JPEG or PNG picture as the body" });

  const start = req.body.subarray(0, 8).toString("hex");
  const kind = KINDS.find((k) => start.startsWith(k.firstBytes));
  if (!kind) return res.status(415).json({ error: "Content-Type says picture, and the file is none" });

  const name = randomUUID() + kind.ending; // our own name, nothing that the sender wrote
  await fs.mkdir(UPLOADS, { recursive: true });
  await fs.writeFile(path.join(UPLOADS, name), req.body);
  res.status(201).location(`/photos/${name}`).json({ photo: `/photos/${name}`, bytes: req.body.length });
});

app.use("/photos", express.static(UPLOADS));

// Sends a form back as plain text, so that we can read what a browser sends for a form with a file in it.
app.post("/echo", express.raw({ type: "multipart/form-data" }), (req, res) => {
  res.type("text/plain").send(req.body);
});

app.use((err, req, res, next) => {
  if (err.status === 413) return res.status(413).json({ error: "a picture may have 5 MB at most" });
  console.error(err);
  res.status(err.status ?? 500).json({ error: "this picture could not be saved" });
});

app.listen(PORT, (error) => {
  if (error) throw error; // for example, the port is taken: another practice server still runs
  console.log(`Practice server listening on http://localhost:${PORT}`);
});
