// Every route under /hives. app.js will mount this router with app.use("/hives", hivesRouter).
const express = require("express");
const { apiaries, hives } = require("../data");

const router = express.Router();

// TODO (task hives_router): move the four hive routes here from app.js (GET /hives, GET /hives/:id, POST /hives,
//   DELETE /hives/:id). Write them on router instead of app, and leave /hives out of their paths: the router
//   is mounted at /hives, so "/" here means /hives and "/:id" means /hives/:id.

module.exports = router;
