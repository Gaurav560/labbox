// Chapter 12: what === compares, and functions that remember. Run it: node remember.js
const mine = ["Neon Lanes", "Slow Sunday"];
const yours = ["Neon Lanes", "Slow Sunday"];
const backup = mine;
console.log(mine === yours, mine === backup);
console.log(mine[0] === yours[0]);

function makeCounter() {
  let count = 0;
  return () => {
    count = count + 1;
    return count;
  };
}

const plays = makeCounter();
const skips = makeCounter();
console.log(plays(), plays(), plays());
console.log(skips());
