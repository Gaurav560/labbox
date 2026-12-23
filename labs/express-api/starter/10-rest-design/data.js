// Hivelog's records, kept in memory for now (a database arrives in chapter 11).
// An apiary is a place where a keeper keeps several hives; a hive is one box of bees.

const apiaries = [
  { id: 1, name: "Manghar Ridge", village: "Manghar" },
  { id: 2, name: "Bhilar Orchard", village: "Bhilar" },
  { id: 3, name: "Tapola Lakeside", village: "Tapola" },
];

const hives = [ // frames: combs covered in bees; status: the keeper's own judgement at the last visit, not a sum
  { id: 1, apiaryId: 1, name: "MR-01", species: "Apis cerana", frames: 8, status: "strong" },
  { id: 2, apiaryId: 1, name: "MR-02", species: "Apis cerana", frames: 6, status: "strong" },
  { id: 3, apiaryId: 1, name: "MR-03", species: "Apis mellifera", frames: 9, status: "weak" },
  { id: 4, apiaryId: 2, name: "BO-01", species: "Apis mellifera", frames: 10, status: "strong" },
  { id: 5, apiaryId: 2, name: "BO-02", species: "Apis cerana", frames: 4, status: "queenless" },
  { id: 6, apiaryId: 3, name: "TL-01", species: "Apis cerana", frames: 7, status: "strong" },
  { id: 7, apiaryId: 3, name: "TL-02", species: "Apis cerana", frames: 5, status: "weak" },
];

const inspections = [
  { id: 1, hiveId: 1, date: "2026-11-02", broodFrames: 3, queenSeen: true },
  { id: 2, hiveId: 3, date: "2026-11-02", broodFrames: 1, queenSeen: true },
  { id: 3, hiveId: 5, date: "2026-11-02", broodFrames: 5, queenSeen: true },
  { id: 4, hiveId: 6, date: "2026-11-02", broodFrames: 1, queenSeen: true },
  { id: 5, hiveId: 3, date: "2026-11-05", broodFrames: 2, queenSeen: false },
  { id: 6, hiveId: 4, date: "2026-11-05", broodFrames: 4, queenSeen: true },
  { id: 7, hiveId: 1, date: "2026-11-09", broodFrames: 5, queenSeen: true },
  { id: 8, hiveId: 2, date: "2026-11-09", broodFrames: 1, queenSeen: false },
  { id: 9, hiveId: 6, date: "2026-11-09", broodFrames: 3, queenSeen: false },
  { id: 10, hiveId: 7, date: "2026-11-09", broodFrames: 5, queenSeen: true },
  { id: 11, hiveId: 4, date: "2026-11-12", broodFrames: 6, queenSeen: true },
  { id: 12, hiveId: 5, date: "2026-11-12", broodFrames: 2, queenSeen: false },
  { id: 13, hiveId: 2, date: "2026-11-16", broodFrames: 3, queenSeen: true },
  { id: 14, hiveId: 3, date: "2026-11-16", broodFrames: 5, queenSeen: true },
  { id: 15, hiveId: 7, date: "2026-11-16", broodFrames: 1, queenSeen: true },
  { id: 16, hiveId: 1, date: "2026-11-19", broodFrames: 2, queenSeen: true },
  { id: 17, hiveId: 5, date: "2026-11-19", broodFrames: 4, queenSeen: true },
  { id: 18, hiveId: 6, date: "2026-11-19", broodFrames: 6, queenSeen: true },
  { id: 19, hiveId: 3, date: "2026-11-23", broodFrames: 1, queenSeen: true },
  { id: 20, hiveId: 4, date: "2026-11-23", broodFrames: 3, queenSeen: true },
  { id: 21, hiveId: 1, date: "2026-11-26", broodFrames: 4, queenSeen: false },
  { id: 22, hiveId: 2, date: "2026-11-26", broodFrames: 6, queenSeen: true },
  { id: 23, hiveId: 6, date: "2026-11-26", broodFrames: 2, queenSeen: true },
  { id: 24, hiveId: 7, date: "2026-11-26", broodFrames: 4, queenSeen: true },
];

// Reads one apiary's inspections. It is async, as reading a file or a database is (chapter 11 makes it real).
// Apiary 2's notebook was never typed in, so reading it fails, the way a broken disk or a lost connection would.
async function loadInspections(apiaryId) {
  await new Promise((resolve) => setTimeout(resolve, 10));
  if (apiaryId === 2) {
    throw new Error("the inspection notebook for apiary 2 could not be read");
  }
  const ids = hives.filter((h) => h.apiaryId === apiaryId).map((h) => h.id);
  return inspections.filter((i) => ids.includes(i.hiveId));
}

module.exports = { apiaries, hives, inspections, loadInspections };
