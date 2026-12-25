// Tuesday, 08:01, again: the platform stops Hivelog while Ravi is signing in. Run it with  node tuesday.js
// It starts server.js on port 3200, sends the first half of a login, then SIGTERM, then the second half, and tells what
// happens. The lines that begin with "Hivelog:" are the messages of Hivelog's own log.
const { spawn } = require("node:child_process");
const net = require("node:net");
const { setTimeout: sleep } = require("node:timers/promises");

const LOGIN = JSON.stringify({ email: "ravi@hivelog.example", password: "waggle-dance-7" });
const HEAD = `POST /login HTTP/1.1\r\nHost: localhost\r\nContent-Type: application/json\r\nContent-Length: ${LOGIN.length}\r\nConnection: close\r\n\r\n`;

async function main() {
  const hivelog = spawn("node", ["server.js"], { env: { ...process.env, PORT: "3200" } });
  hivelog.stderr.pipe(process.stderr);
  hivelog.on("exit", (code, signal) => console.log(signal ? `Hivelog was ended by ${signal}` : `Hivelog ended by itself, exit code ${code}`));
  await new Promise((started) => {
    hivelog.stdout.on("data", (lines) => {
      for (const line of String(lines).trim().split("\n")) {
        const entry = line.startsWith("{") ? JSON.parse(line) : { msg: line }; // a line from console.log is shown as it is
        console.log("  Hivelog:", entry.msg);
      }
      started();
    });
  });

  let answer = "nothing, the connection was cut";
  const phone = net.connect(3200, "127.0.0.1");
  phone.on("data", (bytes) => { answer = String(bytes).split("\r\n")[0]; });
  phone.on("error", () => {}); // a cut connection is reported here; the line "Ravi gets" tells about it
  phone.on("close", () => console.log(`Ravi gets: ${answer}`));

  phone.write(HEAD + LOGIN.slice(0, 20));
  console.log("Ravi sends the first half of his login");
  await sleep(300);
  console.log("The platform sends SIGTERM");
  hivelog.kill("SIGTERM");
  await sleep(300);
  if (phone.destroyed) return; // nobody is there any more
  console.log("Ravi sends the second half");
  phone.write(LOGIN.slice(20));
}

main();
