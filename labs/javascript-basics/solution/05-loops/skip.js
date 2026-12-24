// Chapter 5: leave one lap early, or leave the whole loop.
const titles = ["Monsoon Drive", "Neon Lanes", "Slow Sunday", "Paper Boats", "Rain Intro"];
const seconds = [245, 0, 312, 180, 40];

let total = 0;
for (let i = 0; i < titles.length; i++) {
  if (seconds[i] === 0) {
    console.log("Skipping", titles[i]);
    continue;
  }
  if (total + seconds[i] > 600) {
    console.log("No room for", titles[i]);
    break;
  }
  total = total + seconds[i];
  console.log("Adding", titles[i]);
}
console.log(total, "seconds in the mix");
