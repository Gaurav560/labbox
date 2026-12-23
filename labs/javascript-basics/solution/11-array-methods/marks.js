// Chapter 11: array methods and arrow functions.

function passing(marks) {
  return marks.filter((m) => m >= 40);
}

function sortByLength(words) {
  return [...words].sort((a, b) => a.length - b.length || a.localeCompare(b));
}

if (require.main === module) {
  console.log(passing([72, 30, 90, 40, 39]));
  const fruit = ["banana", "fig", "apple", "kiwi", "date"];
  console.log(sortByLength(fruit), "from", fruit);
}

module.exports = { passing, sortByLength };
