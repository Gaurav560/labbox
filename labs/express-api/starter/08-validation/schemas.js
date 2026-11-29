// What Hivelog accepts from clients, written once as zod schemas (zod 4).
const { z } = require("zod");

const STATUSES = ["strong", "weak", "queenless", "new"];

// The body of POST /hives.
// TODO (task validate_hive): name is text, trimmed, 2 to 20 characters; apiaryId a whole number above 0; species one
//   of "Apis cerana" and "Apis mellifera" (default "Apis cerana"); frames a whole number from 0 to 10 (default 0).
const HiveInput = z.object({});

// The query string of GET /hives. Query values arrive as text, so numbers are coerced.
// TODO (task validate_query): status is one of STATUSES, species one of the two species, apiaryId a whole number
//   above 0 (coerced from text). All three are optional.
const HiveQuery = z.object({});

// zod's issues as a short list a client can read: [{ path: "frames", message: "Too big: ..." }].
function details(error) {
  return error.issues.map((issue) => ({ path: issue.path.join("."), message: issue.message }));
}

module.exports = { HiveInput, HiveQuery, details };
