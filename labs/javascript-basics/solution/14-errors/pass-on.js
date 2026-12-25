// Chapter 14: catch the error you expect, and pass on every other one.
function nameOf(text) {
  try {
    const playlist = JSON.parse(text);
    return playlist.name;
  } catch (error) {
    if (!(error instanceof SyntaxError)) {
      throw error;
    }
    return "(not readable)";
  }
}

console.log(nameOf('{"name":"Rainy day"}'));
console.log(nameOf("{oops"));
console.log(nameOf("null"));
