// Chapter 16: a download that fails, once with a catch and once without.
async function download(title) {
  if (title === "") {
    throw new Error("no title to download");
  }
  return title;
}

async function careful() {
  try {
    console.log("got", await download(""));
  } catch (error) {
    console.log("caught:", error.message);
  }
}

async function careless() {
  console.log("got", await download(""));
}

async function main() {
  await careful();
  await careless();
  console.log("all done");
}

main();
