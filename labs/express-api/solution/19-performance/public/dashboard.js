// The dashboard's code, in its own file: helmet's Content-Security-Policy refuses scripts written inside the page.
// The page asks the same API a phone app would. A relative path (no leading /) keeps it working in the Preview tab.
fetch("hives")
  .then((res) => res.json())
  .then((hives) => {
    document.getElementById("hives").innerHTML = hives
      .map((h) => `<tr><td>${h.name}</td><td>${h.species}</td><td>${h.frames}</td><td class="${h.status}">${h.status}</td></tr>`)
      .join("");
  });
