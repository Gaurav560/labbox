// Chapter 4: an if that gives a value, and a value for when there is none.
function countText(songs) {
  return `${songs} ${songs === 1 ? "song" : "songs"}`;
}

console.log(countText(1), "/", countText(12));

// The volume a listener chose last time, 0 to 100. A new listener has not chosen one yet: undefined.
function startVolume(saved) {
  return saved || 50;
}

console.log(startVolume(80), startVolume(undefined), startVolume(0));
