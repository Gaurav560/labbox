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
  console.log(sameTracks(["Neon Lanes", "Slow Sunday"], ["Neon Lanes", "Slow Sunday"]));
  const nextId = makeIdMaker("track");
  console.log(nextId(), nextId(), nextId());
}

module.exports = { sameTracks, makeIdMaker };
