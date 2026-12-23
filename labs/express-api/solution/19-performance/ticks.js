// The same work twice, once synchronous and once asynchronous, while a timer counts how often the event loop turns.
const zlib = require("node:zlib");
const { promisify } = require("node:util");

const gzip = promisify(zlib.gzip); // zlib.gzip wants a callback; this version gives back a promise

const records = Buffer.alloc(50_000_000, "MR-03;Apis mellifera;9 frames;weak\n"); // 50 MB of hive records

let ticks = 0;
const timer = setInterval(() => { ticks += 1; }, 10);

async function main() {
  const packed = zlib.gzipSync(records); // first the synchronous function
  console.log(`gzipSync:   ${packed.length} bytes, ${ticks} ticks`);

  ticks = 0;
  const packedToo = await gzip(records); // then the asynchronous one
  console.log(`await gzip: ${packedToo.length} bytes, ${ticks} ticks`);
  clearInterval(timer);
}

main();
