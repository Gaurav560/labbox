// Whose is it? A keeper may change only what belongs to their own apiaries; an admin may change everything.
// Both functions make a middleware that runs after requireAuth. idOf(req) says where in the request the id stands.
const pool = require("../db");
const { idFrom } = require("../schemas");

function ownedBy(sql, idOf) {
  return async (req, res, next) => {
    if (req.keeper.role === "admin") return next();
    const { rows } = await pool.query(sql, [idFrom(idOf(req))]);
    if (rows.length > 0 && rows[0].keeper_id !== req.keeper.id) {
      return res.status(403).json({ error: "this belongs to another keeper's apiary" });
    }
    next(); // also when there is no such hive or apiary: the route has its own answer for that
  };
}

// The keeper of the apiary that a hive stands in.
const ownHive = (idOf) =>
  ownedBy("SELECT a.keeper_id FROM hives h JOIN apiaries a ON a.id = h.apiary_id WHERE h.id = $1", idOf);

// The keeper of an apiary.
const ownApiary = (idOf) => ownedBy("SELECT keeper_id FROM apiaries WHERE id = $1", idOf);

module.exports = { ownHive, ownApiary };
