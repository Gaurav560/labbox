// Chapter 19: the capstone, a monthly report.
const fs = require("node:fs");

const round2 = (n) => Math.round(n * 100) / 100;

function readRows(path) {
  const lines = fs.readFileSync(path, "utf8").split("\n");
  const rows = [];
  lines.forEach((line, i) => {
    if (i === 0 || line.trim() === "") {
      return; // the header, or a blank line
    }
    const [date, category, minutesText] = line.trim().split(",");
    const minutes = Number(minutesText);
    const good = Boolean(category) && minutesText !== undefined && minutesText.trim() !== "" && !Number.isNaN(minutes);
    rows.push({ lineNumber: i + 1, date, category, minutes, good });
  });
  return rows;
}

function readTotals(path) {
  const totals = {};
  for (const row of readRows(path)) {
    if (row.good) {
      totals[row.category] = round2((totals[row.category] ?? 0) + row.minutes);
    }
  }
  return totals;
}

function monthlyReport(path) {
  const rows = readRows(path);
  const good = rows.filter((r) => r.good);
  const total = round2(good.reduce((sum, r) => sum + r.minutes, 0));
  const perCategory = {};
  for (const r of good) {
    perCategory[r.category] = round2((perCategory[r.category] ?? 0) + r.minutes);
  }
  return {
    total,
    count: good.length,
    average: good.length === 0 ? 0 : round2(total / good.length),
    perCategory,
    badLines: rows.filter((r) => !r.good).map((r) => r.lineNumber),
  };
}

if (require.main === module) {
  const report = monthlyReport(process.argv[2] ?? "listening.csv");
  console.log(`total ${report.total}, ${report.count} rows, average ${report.average}`);
  for (const [category, sum] of Object.entries(report.perCategory)) {
    console.log(`  ${category}: ${sum}`);
  }
  console.log(`bad lines ${JSON.stringify(report.badLines)}`);
}

module.exports = { readTotals, monthlyReport };
