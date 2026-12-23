// Not Hivelog: a small program that weighs the hives every 2 seconds. The scales are slow, one reading takes a second.
const { setTimeout: sleep } = require("node:timers/promises");

let reading = Promise.resolve(); // the reading in progress

async function weigh() {
  console.log("weighing the hives ...");
  await sleep(1000);
  console.log("the weights are saved");
}

const timer = setInterval(() => { reading = weigh(); }, 2000);

let stopping = false;
function stop(signal) {
  if (stopping) return; // a second signal changes nothing
  stopping = true;
  console.log(`${signal}: no new readings`);
  clearInterval(timer);
  reading.then(() => process.exit(0)); // the reading in progress is finished first, then the program ends: all went well
  setTimeout(() => process.exit(1), 5000).unref(); // scales that never answer must not hold us up
}

process.on("SIGTERM", stop);
