// Chapter 11: a famous JavaScript puzzle.
console.log(["10", "10", "10"].map(parseInt));
console.log(["10", "10", "10"].map((s) => parseInt(s)));
console.log(["10", "10", "10"].map(Number));
