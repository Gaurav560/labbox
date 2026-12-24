// Chapter 13: import names what it needs from the other file.
import { appName, formatLength } from "./format.mjs";

console.log(`${appName}: ${formatLength(245)}`);
