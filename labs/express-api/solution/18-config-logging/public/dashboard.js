// The dashboard's code, in its own file: helmet's Content-Security-Policy refuses scripts written inside the page.
// The page asks the same API a phone app would. A relative path (no leading /) keeps it working in the Preview tab.
fetch("hives")
  .then((res) => res.json())
  .then((hives) => {
    const table = document.getElementById("hives");
    table.replaceChildren(); // take "Loading..." away
    for (const h of hives) {
      const row = table.insertRow();
      // People typed these values, so they go in as text (textContent), never as HTML (innerHTML).
      for (const value of [h.name, h.species, h.frames, h.status]) row.insertCell().textContent = value;
      row.lastChild.className = h.status; // style.css colours weak and queenless
    }
  });
