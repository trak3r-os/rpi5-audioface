{
// The chapter being read, marked in the list.
const links = [...document.querySelectorAll("nav.chapters a")];
const chapters = links.map(a => document.getElementById(decodeURIComponent(a.hash.slice(1))));
function mark() {
  const here = Math.max(chapters.findLastIndex(h => h.getBoundingClientRect().top < innerHeight / 3), 0);
  links.forEach((a, n) => {
    if (n !== here) return a.removeAttribute("aria-current");
    if (a.ariaCurrent) return;
    a.setAttribute("aria-current", "true");
    const list = a.parentElement;
    if (a.offsetTop < list.scrollTop || a.offsetTop + a.offsetHeight > list.scrollTop + list.clientHeight)
      list.scrollTop = a.offsetTop - list.clientHeight / 2;
  });
}
addEventListener("scroll", mark, {passive: true});
addEventListener("resize", mark);
mark();
document.querySelectorAll("details.chapters a").forEach(a => a.onclick = () => a.closest("details").open = false);

// Find: every paragraph, row and item, under its nearest heading. All the words must be there.
const plain = text => text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const parts = [];
let heading = null;
for (const node of document.querySelectorAll(".text :is(h2,h3,p,li,tr,pre)")) {
  if (node.closest("details")) continue;
  if (/^H[23]$/.test(node.tagName)) heading = node;
  if (heading) parts.push({heading, node, title: node === heading, text: node.textContent.replace(/\s+/g, " ").trim()});
}
const box = document.getElementById("find"), list = document.getElementById("found");
document.getElementById("finder").hidden = false;
function find() {
  const words = plain(box.value).split(/\s+/).filter(Boolean), seen = new Set();
  const spot = (text, word) => (" " + plain(text)).search(new RegExp("[^a-z0-9]" + word.replace(/[^a-z0-9]/g, "\\$&")));
  const phrase = p => plain(p.text).includes(words.join(" "));
  const hits = words.length && box.value.trim().length > 1 ? parts.filter(p => {
    const whole = p.text + " " + p.heading.textContent;
    return words.every(w => spot(whole, w) >= 0) && words.some(w => spot(p.text, w) >= 0);
  }).sort((a, b) => b.title - a.title || phrase(b) - phrase(a)).filter(p => !seen.has(p.heading) && seen.add(p.heading)).slice(0, 8) : [];
  list.replaceChildren(...hits.map(({heading, node, title, text}) => {
    const item = document.createElement("li"), link = document.createElement("a");
    const at = text.lastIndexOf(" ", Math.max(spot(text, words.find(w => spot(text, w) >= 0)) - 40, 0)) + 1;
    link.href = "#" + heading.id;
    link.append(Object.assign(document.createElement("b"), {textContent: heading.textContent}));
    if (!title) link.append(Object.assign(document.createElement("span"),
      {textContent: (at ? "…" : "") + text.slice(at, at + 130) + (text.length > at + 130 ? "…" : "")}));
    link.onclick = e => {
      e.preventDefault();
      list.hidden = true;
      history.replaceState(null, "", link.hash);
      node.scrollIntoView({block: title ? "start" : "center"});
    };
    item.append(link);
    return item;
  }));
  if (!hits.length && box.value.trim().length > 1) list.innerHTML = "<li><p>Nothing found. Try another word.</p></li>";
  list.hidden = !list.children.length;
}
box.oninput = box.onfocus = find;
box.onkeydown = e => {
  if (e.key === "Enter") list.querySelector("a")?.click();
  if (e.key === "ArrowDown") { e.preventDefault(); list.querySelector("a")?.focus(); }
};
list.onkeydown = e => {
  const step = {ArrowDown: "nextElementSibling", ArrowUp: "previousElementSibling"}[e.key];
  if (!step) return;
  e.preventDefault();
  (document.activeElement.closest("li")[step]?.querySelector("a") ?? (e.key === "ArrowUp" ? box : null))?.focus();
};
addEventListener("keydown", e => { if (e.key === "Escape") list.hidden = true; });
addEventListener("pointerdown", e => { if (!e.target.closest(".find")) list.hidden = true; });
}
