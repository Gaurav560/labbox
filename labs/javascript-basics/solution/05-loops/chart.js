// Chapter 5: a loop inside a loop. One row for each day, one # for each song.
const days = ["Mon", "Tue", "Wed"];
const songs = [4, 2, 6];

for (let d = 0; d < days.length; d++) {
  let row = days[d] + " ";
  for (let s = 0; s < songs[d]; s++) {
    row = row + "#";
  }
  console.log(row);
}
