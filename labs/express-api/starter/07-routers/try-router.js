// A practice file, not a part of Hivelog: it asks the hives router some questions, whether app.js mounts it or not.
// The router stands at /somewhere here, in a small app of its own. Run it with  node try-router.js
const express = require("express");
const router = require("./routes/hives");

const app = express();
app.use(express.json());
app.use("/somewhere", router);

const questions = [
  ["GET", "/somewhere"],
  ["GET", "/somewhere/3"],
  ["POST", "/somewhere", { name: "MR-04", apiaryId: 1 }],
  ["DELETE", "/somewhere/8"],
  ["GET", "/somewhere/8"],
];

// Port 0 means "any free port", so this also works while Hivelog runs on 3000.
const server = app.listen(0, async () => {
  for (const [method, path, body] of questions) {
    // fetch sends a request from JavaScript, as curl does from the terminal.
    const res = await fetch(`http://localhost:${server.address().port}${path}`, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const text = await res.text();
    console.log(method, path, res.status, text.split("\n")[0].slice(0, 70)); // the start of the first line is enough
  }
  server.close(); // no more questions, so the program can end
});
