// Chapter 15: where do the methods live? Once, on the prototype.
class Track {
  constructor(title) {
    this.title = title;
  }

  label() {
    return `Now playing: ${this.title}`;
  }
}

class Podcast extends Track {}

const episode = new Podcast("Night Shift");
console.log(episode.label());
console.log("in the object itself:", Object.keys(episode));

let place = Object.getPrototypeOf(episode);
while (place !== null) {
  console.log(place.constructor.name, "has label:", Object.hasOwn(place, "label"));
  place = Object.getPrototypeOf(place);
}
