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

module.exports = { apiaries, hives };
