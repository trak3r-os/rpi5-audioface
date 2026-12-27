// What is ticked and what is being built stay in this browser.
{
const KEY = "rpi-audio-build";
const root = document.documentElement, $ = id => document.getElementById(id);
const boxes = [...document.querySelectorAll("input[type=checkbox]")], kinds = [...document.querySelectorAll("[name=kind]")];
let saved = {};
try { saved = JSON.parse(localStorage.getItem(KEY)) ?? {}; } catch { }
const ticked = new Set(saved.ticked);

function count() {
  // The parts that carry a label ("optional") are not missed.
  const parts = boxes.filter(b => b.id.startsWith("bom-") && b.offsetParent && !b.parentNode.querySelector("i"));
  const have = parts.filter(b => b.checked).length;
  $("count").textContent = have === parts.length ? "You have all you need" : `${have} of ${parts.length} needed parts`;
  $("clear").hidden = !boxes.some(b => b.checked);
}

function keep() {
  try { localStorage.setItem(KEY, JSON.stringify({kind: root.dataset.kind, ticked: boxes.filter(b => b.checked).map(b => b.id)})); }
  catch { }
  count();
}

function choose(kind) {
  root.dataset.kind = kind;
  kinds.forEach(k => k.checked = k.value === kind);
}

boxes.forEach(b => { b.checked = ticked.has(b.id); b.onchange = keep; });
kinds.forEach(k => k.onchange = () => { choose(k.value); keep(); });
choose(location.search === "?hub" || saved.kind === "hub" ? "hub" : "box");
$("kind").hidden = false;
count();
$("clear").onclick = () => {
  boxes.forEach(b => b.checked = false);
  keep();
  $("kind").querySelector(":checked").focus();
};
addEventListener("storage", e => { if (e.key === KEY) location.reload(); });

$("copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText($("commands").innerText.trim() + "\n");
    $("copy").textContent = "Copied";
  } catch { getSelection().selectAllChildren($("commands")); }
};

// On paper there is nothing to open.
let closed = [];
addEventListener("beforeprint", () => {
  closed = [...document.querySelectorAll("details:not([open])")];
  closed.forEach(d => d.open = true);
});
addEventListener("afterprint", () => closed.forEach(d => d.open = false));
if (location.hash) document.querySelector(location.hash)?.scrollIntoView();
}
