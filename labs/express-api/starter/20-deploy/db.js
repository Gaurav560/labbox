// One pool of connections to Postgres, shared by every route.
// pg reads where to connect from the environment variables PGHOST, PGUSER, PGPASSWORD and PGDATABASE,
// which this lab sets for you (try: env | grep PG).
const { Pool } = require("pg");
const log = require("./log");

const pool = new Pool({ max: 5 });

// Between two queries the pool keeps its connections open. When Postgres restarts it cuts them, and the pool reports each
// one as an "error" event. Node ends a program that has an "error" event nobody listens to, so Hivelog listens: a line in
// the log, and the pool opens a new connection for the next query.
pool.on("error", (err) => log.warn({ err: err.message }, "lost an idle connection to Postgres"));

module.exports = pool;
