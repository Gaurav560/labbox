// Chapter 16: ask the music server for its songs. Start server.js first, in another terminal.
async function getJson(path) {
  const response = await fetch(`http://127.0.0.1:3000${path}`);
  console.log(path, "answered with", response.status, "ok:", response.ok);
  if (!response.ok) {
    throw new Error(`nothing useful at ${path}`);
  }
  return await response.json();
}

async function main() {
  try {
    const songs = await getJson("/songs");
    for (const song of songs) {
      console.log("  ", song.title, song.seconds);
    }
    await getJson("/albums");
  } catch (error) {
    console.log("caught:", error.message);
    if (error.cause) {
      console.log("because of:", error.cause.code);
    }
  }
}

main();
