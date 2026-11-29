// Starts Hivelog: run it with  node server.js  (stop it with Ctrl + C).
const app = require("./app");

const PORT = process.env.PORT || 3000;

app.listen(PORT, (error) => {
  if (error) throw error; // for example, another Hivelog is already using the port
  console.log(`Hivelog listening on http://localhost:${PORT}`);
});
