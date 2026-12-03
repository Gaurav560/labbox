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
  console.log(sameTracks(["Neon Lanes", "Slow Sunday"], ["Neon Lanes", "Slow Sunday"]));
  const nextId = makeIdMaker("track");
  console.log(nextId(), nextId(), nextId());
}

module.exports = { sameTracks, makeIdMaker };
