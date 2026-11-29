// One logger for all of Hivelog: pino writes one JSON object per line, which log tools can search and count.
const pino = require("pino");
const config = require("./config");

module.exports = pino({ level: config.logLevel });
