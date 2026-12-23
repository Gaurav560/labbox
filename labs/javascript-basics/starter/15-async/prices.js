// Chapter 16: promises and async/await.

async function fetchAll(items, fetchPrice) {
  // TODO (task fetch_all): this works, but waits for one price before asking for the next.
  // Start every fetch at once and still return the prices in the items' order.
  const prices = [];
  for (const item of items) {
    prices.push(await fetchPrice(item));
  }
  return prices;
}

async function retry(task, times) {
  // TODO (task retry): call the async task up to times times; return the first success,
  // or throw the last error when every try fails
  return task();
}

// Your own tries go in here, where await works. It runs only when you start this file yourself: Check skips it.
async function main() {
  const fetchPrice = (item) => new Promise((resolve) => setTimeout(() => resolve(item.length * 5), 100));
  const start = Date.now();
  console.log(await fetchAll(["cookie", "bun", "poha"], fetchPrice), `after ${Date.now() - start} ms`);

  await tryRetry(2, 5);
  await tryRetry(9, 2);
}

/** Gives retry a task that fails a number of times before it works, and prints how that ended. */
async function tryRetry(failures, times) {
  let calls = 0;
  const task = async () => {
    calls++;
    if (calls <= failures) {
      throw new Error(`call ${calls} failed`);
    }
    return "ok";
  };
  try {
    const value = await retry(task, times);
    console.log(`${failures} failures, up to ${times} tries: gave "${value}" after call ${calls}`);
  } catch (error) {
    console.log(`${failures} failures, up to ${times} tries: threw "${error.message}" after call ${calls}`);
  }
}

if (require.main === module) {
  main();
}

module.exports = { fetchAll, retry };
