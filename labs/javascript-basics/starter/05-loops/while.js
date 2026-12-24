// Chapter 5: loops for when nobody knows the number of laps.
// Mixtape has 100 listeners, and the number doubles every month. When does it reach 5,000?
let listeners = 100;
let months = 0;
while (listeners < 5000) {
  listeners = listeners * 2;
  months++;
}
console.log(`${listeners} listeners after ${months} months`);

// A sleep timer, in seconds. Mixtape looks at it between two songs, never in the middle of one.
const titles = ["Monsoon Drive", "Neon Lanes", "Slow Sunday"];
const seconds = [245, 198, 312];
let timer = 400;
let i = 0;
do {
  console.log("Playing", titles[i]);
  timer = timer - seconds[i];
  i++;
} while (timer > 0 && i < titles.length);
console.log("Good night");
