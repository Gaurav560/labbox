// Every route under /hives. app.js will mount this router at /hives (task mount_router).
const express = require("express");
const { apiaries, hives } = require("../data");

const router = express.Router();

// TODO (task hives_router): the four hive routes of app.js belong here (GET /hives, GET /hives/:id, POST /hives,
//   DELETE /hives/:id), as routes of this router. Their paths start after the /hives where the router is mounted,
//   as in routes/apiaries.js.

module.exports = router;
