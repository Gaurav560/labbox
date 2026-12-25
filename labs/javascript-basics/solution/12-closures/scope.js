// Chapter 12: where a name can be seen. This program ends with an error on purpose.
const app = "Mixtape";

function rainMix() {
  const mood = "rainy";
  for (const title of ["Monsoon Drive", "Paper Boats"]) {
    console.log(`${app}, for a ${mood} day: ${title}`);
  }
}

rainMix();
console.log(mood);
