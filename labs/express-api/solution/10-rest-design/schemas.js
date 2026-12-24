// What Hivelog accepts from clients, written once as zod schemas (zod 4).
const { z } = require("zod");

const STATUSES = ["strong", "weak", "queenless", "new"];

// The body of POST /hives.
const HiveInput = z.object({
  name: z.string().trim().min(2).max(20),
  apiaryId: z.number().int().positive(),
  species: z.enum(["Apis cerana", "Apis mellifera"]).default("Apis cerana"),
  frames: z.number().int().min(0).max(10).default(0),
});

// What may change about a hive that is there already: PUT sends all four fields, PATCH at least one of them.
// No .default() here: it would fill in a field that the client left out, and a PATCH must leave that field alone.
const HiveUpdate = z.object({
  name: z.string().trim().min(2).max(20),
  species: z.enum(["Apis cerana", "Apis mellifera"]),
  frames: z.number().int().min(0).max(10),
  status: z.enum(STATUSES),
});
const HivePatch = HiveUpdate.partial().refine((changes) => Object.keys(changes).length > 0, {
  message: "send at least one of name, species, frames and status",
});

// The query string of GET /hives. Query values arrive as text, so numbers are coerced.
const HiveQuery = z.object({
  status: z.enum(STATUSES).optional(),
  species: z.enum(["Apis cerana", "Apis mellifera"]).optional(),
  apiaryId: z.coerce.number().int().positive().optional(),
});

// zod's issues as a short list a client can read: [{ path: "frames", message: "Too big: ..." }].
function details(error) {
  return error.issues.map((issue) => ({ path: issue.path.join("."), message: issue.message }));
}

module.exports = { HiveInput, HiveUpdate, HivePatch, HiveQuery, details };
