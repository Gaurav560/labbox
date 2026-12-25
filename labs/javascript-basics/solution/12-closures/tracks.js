// Chapter 12: comparing playlists, and ids that count up.

function sameTracks(a, b) {
  return a.length === b.length && a.every((track, i) => track === b[i]);
}

function makeIdMaker(prefix) {
  let n = 0;
  return () => {
    n = n + 1;
    return `${prefix}-${n}`;
  };
}

if (require.main === module) {
  const mine = ["Neon Lanes", "Slow Sunday"];
  console.log(sameTracks(mine, ["Neon Lanes", "Slow Sunday"]), sameTracks(mine, ["Slow Sunday", "Neon Lanes"]), sameTracks(["Neon Lanes"], mine));
  const nextId = makeIdMaker("track");
  const nextMix = makeIdMaker("mix");
  console.log(nextId(), nextId(), nextMix(), nextId());
}

module.exports = { sameTracks, makeIdMaker };
