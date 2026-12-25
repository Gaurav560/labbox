// Chapter 19: the first column of listening.csv, read as real dates.
const fs = require("node:fs");

const first = new Date("2026-11-01");
const last = new Date("2026-11-30");
const oneDay = 24 * 60 * 60 * 1000;
console.log(first);
console.log((last - first) / oneDay, "days from the first to the last");

const forPeople = new Intl.DateTimeFormat("en-IN", { dateStyle: "full", timeZone: "UTC" });
console.log(forPeople.format(first));

// On which day of the week does this listener use Mixtape most?
const weekday = new Intl.DateTimeFormat("en-IN", { weekday: "long", timeZone: "UTC" });
const entries = {};
for (const line of fs.readFileSync("listening.csv", "utf8").split("\n").slice(1)) {
  const date = line.split(",")[0];
  if (date !== "") {
    const day = weekday.format(new Date(date));
    entries[day] = (entries[day] ?? 0) + 1;
  }
}
console.log(entries);
