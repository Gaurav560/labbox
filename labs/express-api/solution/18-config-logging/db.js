// One pool of connections to Postgres, shared by every route.
// pg reads where to connect from the environment variables PGHOST, PGUSER, PGPASSWORD and PGDATABASE,
// which this lab sets for you (try: env | grep PG).
const { Pool } = require("pg");

const pool = new Pool({ max: 5 });

module.exports = pool;
