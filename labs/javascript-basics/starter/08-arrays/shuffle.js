// Chapter 8: a random song, and a fair shuffle.
const playlist = ["Monsoon Drive", "Neon Lanes", "Slow Sunday"];

const pick = Math.floor(Math.random() * playlist.length);
console.log("a random song:", playlist[pick]);

function shuffle(songs) {
  const mixed = [...songs];
  for (let last = mixed.length - 1; last > 0; last--) {
    const other = Math.floor(Math.random() * (last + 1));
    const kept = mixed[last];
    mixed[last] = mixed[other];
    mixed[other] = kept;
  }
  return mixed;
}

console.log("shuffled:", shuffle(playlist));

// Is it fair? Shuffle 60,000 times each way, and count how often each song comes first.
const ours = [0, 0, 0];
const withSort = [0, 0, 0];
for (let i = 0; i < 60000; i++) {
  const a = shuffle(playlist);
  ours[playlist.indexOf(a[0])]++;
  const b = [...playlist].sort(() => Math.random() - 0.5);
  withSort[playlist.indexOf(b[0])]++;
}
console.log("our shuffle:", ours);
console.log("with sort:  ", withSort);
