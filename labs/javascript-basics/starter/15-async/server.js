// Chapter 16: a very small music server. Start it in its own terminal, and stop it with Ctrl+C.
const http = require("node:http");

const songs = [
  { title: "Monsoon Drive", seconds: 245 },
  { title: "Neon Lanes", seconds: 198 },
  { title: "Slow Sunday", seconds: 312 },
];

const server = http.createServer((request, response) => {
  const found = request.url === "/songs";
  const status = found ? 200 : 404;
  console.log(request.method, request.url, status);
  response.writeHead(status, { "Content-Type": "application/json" });
  response.end(JSON.stringify(found ? songs : { error: "not found" }));
});

server.listen(3000, "127.0.0.1", () => {
  console.log("The music server is ready at http://127.0.0.1:3000");
});
