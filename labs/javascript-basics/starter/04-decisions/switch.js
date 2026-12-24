// Chapter 4: one value, several fixed answers.
function mixFor(day) {
  switch (day) {
    case "Fri":
      return "Party mix";
    case "Sat":
    case "Sun":
      return "Weekend mix";
    default:
      return "Focus mix";
  }
}

console.log(mixFor("Fri"), "/", mixFor("Sun"), "/", mixFor("Tue"));

// Without return, each case needs a break at its end. One is missing here.
const today = "Fri";
switch (today) {
  case "Fri":
    console.log("Playing the Party mix");
  case "Sat":
  case "Sun":
    console.log("Playing the Weekend mix");
    break;
  default:
    console.log("Playing the Focus mix");
}
