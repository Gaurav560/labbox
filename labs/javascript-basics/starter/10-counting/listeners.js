// Chapter 10: who is listening to what? The keys are listener numbers.
const playing = new Map();
playing.set(7, "Neon Lanes");
playing.set(12, "Slow Sunday");
playing.set(7, "Monsoon Drive");
console.log(playing.size, playing.get(7));

playing.delete(12);
console.log(playing.has(12), playing.get(12));

playing.set(3, "Rainy Evening");
for (const [listener, title] of playing) {
  console.log(listener, title);
}
