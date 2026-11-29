// What Hivelog accepts from clients, written once as zod schemas (zod 4).
const { z } = require("zod");

const STATUSES = ["strong", "weak", "queenless", "new"];
const SPECIES = ["Apis cerana", "Apis mellifera"];

const HiveInput = z.object({
  name: z.string().trim().min(2).max(20),
  apiaryId: z.number().int().positive(),
  species: z.enum(SPECIES).default("Apis cerana"),
  frames: z.number().int().min(0).max(10).default(0),
});

const HiveQuery = z.object({
  status: z.enum(STATUSES).optional(),
  species: z.enum(SPECIES).optional(),
  apiaryId: z.coerce.number().int().positive().optional(),
  name: z.string().max(20).optional(), // the start of a name: ?name=MR finds MR-01, MR-02 and MR-03
});

const ApiaryInput = z.object({
  name: z.string().trim().min(3).max(40),
  village: z.string().trim().min(2).max(40),
});

const Page = z.object({
  page: z.coerce.number().int().min(1).default(1),
  perPage: z.coerce.number().int().min(1).max(50).default(10),
});

function details(error) {
  return error.issues.map((issue) => ({ path: issue.path.join("."), message: issue.message }));
}

// A route parameter that should be an id: a whole number above 0, or null.
function idFrom(text) {
  const id = Number(text);
  return Number.isInteger(id) && id > 0 ? id : null;
}

module.exports = { HiveInput, HiveQuery, ApiaryInput, Page, details, idFrom };
