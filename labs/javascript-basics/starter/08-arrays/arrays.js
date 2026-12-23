// Chapter 8: arrays.

function topN(numbers, n) {
  // TODO (task top_n): the n biggest numbers, biggest first, without changing numbers
  return [];
}

function unique(items) {
  // TODO (task unique): each item once, in the order they first appear
  return items;
}

if (require.main === module) {
  const marks = [72, 45, 90, 66];
  console.log(topN(marks, 2), "from", marks);
  console.log(unique(["jelly", "cookie", "jelly", "mint"]));
}

module.exports = { topN, unique };
