// Chapter 12: the old word var, and its two surprises.
function albums() {
  for (var i = 1; i <= 2; i++) {
    console.log("Album", i);
    for (var i = 1; i <= 3; i++) {
      console.log("  song", i);
    }
  }
}

albums();

console.log("Now playing:", song);
var song = "Neon Lanes";
