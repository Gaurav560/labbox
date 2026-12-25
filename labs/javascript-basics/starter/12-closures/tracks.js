// Chapter 12: comparing playlists, and ids that count up.

function sameTracks(a, b) {
  // TODO (task same_tracks): true when a and b hold the same tracks in the same order
  return a === b;
}

function makeIdMaker(prefix) {
  // TODO (task id_maker): give back a function; each call gives the next id: prefix-1, prefix-2, ...
  return () => prefix;
}

if (require.main === module) {
  const mine = ["Neon Lanes", "Slow Sunday"];
  console.log(sameTracks(mine, ["Neon Lanes", "Slow Sunday"]), sameTracks(mine, ["Slow Sunday", "Neon Lanes"]), sameTracks(["Neon Lanes"], mine));
  const nextId = makeIdMaker("track");
  const nextMix = makeIdMaker("mix");
  console.log(nextId(), nextId(), nextMix(), nextId());
}

module.exports = { sameTracks, makeIdMaker };
