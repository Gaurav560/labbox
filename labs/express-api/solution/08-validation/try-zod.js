// A practice file, not a part of Hivelog: what does zod say to a keeper's note? Change a body and run it again.
const { z } = require("zod");

const NoteInput = z.object({
  text: z.string().trim().min(3).max(200),
  hiveId: z.number().int().positive(),
  kind: z.enum(["inspection", "feeding", "repair"]).default("inspection"),
  minutes: z.number().int().min(0).max(240).default(10),
});

const bodies = [
  { text: "  Queen seen  ", hiveId: 3, colour: "red" },
  { text: " ok ", hiveId: "3", minutes: 300 },
  {},
  { text: "New lid", hiveId: 1.5, kind: "painting" },
];

for (const body of bodies) {
  const result = NoteInput.safeParse(body);
  console.log(JSON.stringify(body));
  if (result.success) {
    console.log("  data:", JSON.stringify(result.data));
  } else {
    for (const issue of result.error.issues) console.log(`  ${issue.path.join(".")}: ${issue.message}`);
  }
}
