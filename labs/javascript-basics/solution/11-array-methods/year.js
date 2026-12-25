// Chapter 11: a listener's year. Every play of a song is one object: { artist, title, seconds }.

function topArtists(plays, n) {
  const time = {};
  for (const play of plays) {
    time[play.artist] = (time[play.artist] ?? 0) + play.seconds;
  }
  const ranking = Object.entries(time).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  return ranking.slice(0, n).map((pair) => pair[0]);
}

if (require.main === module) {
  const year = [
    { artist: "Blue Umbrella", title: "Paper Boats", seconds: 180 },
    { artist: "The Lanes", title: "Neon Lanes", seconds: 198 },
    { artist: "Blue Umbrella", title: "Paper Boats", seconds: 180 },
    { artist: "Monsoon Club", title: "Monsoon Drive", seconds: 245 },
    { artist: "The Lanes", title: "Slow Sunday", seconds: 312 },
    { artist: "Blue Umbrella", title: "Rain Intro", seconds: 40 },
  ];
  console.log(topArtists(year, 2));
}

module.exports = { topArtists };
