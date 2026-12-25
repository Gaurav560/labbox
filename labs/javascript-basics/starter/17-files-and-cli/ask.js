// Chapter 17: a program that asks questions while it runs. Leave it with Ctrl+C.
const readline = require("node:readline/promises");

const songs = [
  { title: "Monsoon Drive", seconds: 245 },
  { title: "Neon Lanes", seconds: 198 },
  { title: "Slow Sunday", seconds: 312 },
];
const digitsOnly = /^\d+$/;

async function main() {
  const terminal = readline.createInterface({ input: process.stdin, output: process.stdout });
  try {
    const name = await terminal.question("What is your name? ");
    let minutes = await terminal.question(`Hello, ${name}! How many minutes do you have? `);
    while (!digitsOnly.test(minutes.trim())) {
      minutes = await terminal.question("Please type a whole number, like 10: ");
    }
    let left = Number(minutes) * 60;
    for (const song of songs) {
      if (song.seconds > left) {
        break;
      }
      console.log("Playing", song.title);
      left = left - song.seconds;
    }
    console.log(`${left} seconds left. Goodbye, ${name}!`);
  } catch (error) {
    if (error.name !== "AbortError") {
      throw error;
    }
    console.log("\nYou left with Ctrl+C. Goodbye!");
  } finally {
    terminal.close();
  }
}

main();
