// The check loads this file into programs that it starts (node --require). When code ends the program with process.exit,
// it says on stderr from which line. It changes nothing else.
const { writeSync } = require("node:fs");
const exit = process.exit;
process.exit = (code) => {
  writeSync(2, `\n@@exit\n${new Error().stack.split("\n").slice(1).join("\n")}\n`);
  exit.call(process, code);
};
