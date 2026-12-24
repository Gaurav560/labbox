// Chapter 13: folders inside folders. A function that calls itself counts all the songs.
const library = {
  songs: ["Monsoon Drive"],
  folders: [
    { songs: ["Neon Lanes", "Slow Sunday"], folders: [] },
    { songs: [], folders: [{ songs: ["Paper Boats"], folders: [] }] },
  ],
};

function countSongs(folder) {
  let count = folder.songs.length;
  for (const inner of folder.folders) {
    count = count + countSongs(inner);
  }
  return count;
}

console.log(countSongs(library), "songs");
