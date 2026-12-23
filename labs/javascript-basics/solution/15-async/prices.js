// Chapter 16: promises and async/await.

async function fetchAll(items, fetchPrice) {
  return Promise.all(items.map((item) => fetchPrice(item)));
}

async function retry(task, times) {
  let lastError;
  for (let i = 0; i < times; i++) {
    try {
      return await task();
    } catch (e) {
      lastError = e;
    }
  }
  throw lastError;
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
