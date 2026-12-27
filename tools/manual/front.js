// The working panel: it follows the graph of real screens that tools/ui-demo.py made, and draws their pixels.
{
const $ = id => document.getElementById(id);
const CW = 1, CCW = 2, PUSH = 3, BACK = 4, LATER = 5;                 // the columns of a node
const EVENTS = {cw: CW, ccw: CCW, push: PUSH, back: BACK};
const LIMIT = -1, LIVE = -2, PLACE = -10, HOME = 1, REST = 2;        // as in tools/ui-demo.py
const LEVELS = 1, CHECK = 4, SILENT = 7;                             // places by number; SILENT is the muted rig
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const hint = $("note").textContent;
let graph, bitmaps, at, left, recent, phase = 0, angle = 0, later, playing;

async function unpack(id) {
  const bytes = Uint8Array.from(atob($(id).textContent), c => c.charCodeAt(0));
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate"))).arrayBuffer();
}

const small = Object.assign(document.createElement("canvas"), {width: 128, height: 64});
function draw(canvas, node, phase) {
  const loop = graph.clips[graph.nodes[node][0]], start = loop[phase % loop.length] * 1024;
  const pen = small.getContext("2d"), image = pen.createImageData(128, 64);
  for (let y = 0; y < 64; y++) for (let x = 0; x < 128; x++) {
    const lit = bitmaps[start + (y >> 3) * 128 + x] >> (y & 7) & 1;
    image.data.set(lit ? [213, 245, 255, 255] : [2, 9, 13, 255], (y * 128 + x) * 4);
  }
  pen.putImageData(image, 0, 0);
  const large = canvas.getContext("2d");
  large.imageSmoothingEnabled = false;
  large.drawImage(small, 0, 0, canvas.width, canvas.height);
}

const placeOf = node => graph.bounds.findLastIndex(first => first <= node);
const muted = () => graph.silent.includes(left[LEVELS]);

function reset(silent) {
  left = [...graph.places];           // the node of Home where each place was left
  recent = [];                        // the places that were changed, the last one first
  if (silent) left[LEVELS] = graph.muted;
}

// The live screen shows the last thing that was changed; a silent rig comes first, as on the box.
function live() {
  const place = muted() ? LEVELS : recent.find(p => left[p] !== graph.places[p]) ?? 0;
  return graph.nodes[left[place]][BACK];
}

function enter(place) {
  return place === CHECK && muted() ? graph.nodes[graph.trouble][PUSH] : left[place];
}

function show(node) {
  at = node;
  const place = placeOf(at);
  if (graph.kinds[at] === HOME && place < SILENT && left[place] !== at) {
    left[place] = at;
    recent = [place, ...recent.filter(p => p !== place)];
  }
  phase = 0;
  draw($("oled"), at, phase);
  $("reads").textContent = graph.texts[graph.nodes[at][0]];
  clearTimeout(later);
  if (graph.nodes[at][LATER] !== LIMIT) later = setTimeout(() => follow(LATER), 2000);
}

function follow(event) {
  let to = graph.nodes[at][event];
  if (to === LIMIT) return false;
  if (placeOf(at) === SILENT && (to === LIVE || to === PLACE - CHECK)) left[LEVELS] = graph.places[LEVELS];   // solved
  if (to <= PLACE) to = enter(PLACE - to);
  else if (to === LIVE || graph.kinds[to] === REST && placeOf(to) !== SILENT) to = live();
  show(to);
  return true;
}

function act(event) {
  if (event === CW || event === CCW) {
    angle += event === CW ? 24 : -24;
    $("knob").firstElementChild.style.rotate = angle + "deg";
  }
  return follow(event);
}

function touch(event) {
  if (!graph) return;
  stop();
  const note = act(event) ? graph.nodes[at][CW] === LIVE ? "The box would now stop. Touch any control to go on." : hint
    : "The demo stops here. The box itself goes on: the guide says what comes next.";
  $("note").textContent = note;
}

function stop() {
  clearTimeout(playing);
  document.querySelectorAll("#tours button").forEach(b => b.ariaPressed = "false");
}

function play(button, silent, steps) {
  stop();
  button.ariaPressed = "true";
  reset(silent);
  show(silent ? graph.trouble : live());
  let n = 0;
  const say = () => {
    if (n === steps.length) {
      $("note").textContent = "Now you: the knob is yours.";
      return stop();
    }
    const [says, event] = steps[n++];
    if (says) $("note").textContent = says;
    playing = setTimeout(() => { act(EVENTS[event]); playing = setTimeout(say, says ? 900 : 250); }, says ? 1700 : 300);
  };
  say();
}

// The knob: dragging round it turns it, a press without turning pushes it.
const knob = $("knob");
let grip = null, turned = false;
const bearing = e => {
  const box = knob.getBoundingClientRect();
  return Math.atan2(e.clientY - box.top - box.height / 2, e.clientX - box.left - box.width / 2) * 180 / Math.PI;
};
knob.addEventListener("pointerdown", e => { grip = bearing(e); turned = false; knob.setPointerCapture(e.pointerId); });
knob.addEventListener("pointermove", e => {
  if (grip === null) return;
  const moved = (bearing(e) - grip + 540) % 360 - 180;
  if (Math.abs(moved) < 24) return;
  turned = true;
  grip += Math.sign(moved) * 24;
  touch(moved > 0 ? CW : CCW);
});
for (const end of ["pointerup", "pointercancel"]) knob.addEventListener(end, () => grip = null);
knob.addEventListener("click", () => { if (!turned) touch(PUSH); turned = false; });
let rolled = 0;
knob.addEventListener("wheel", e => {
  e.preventDefault();
  rolled += e.deltaMode ? e.deltaY * 30 : e.deltaY;
  if (Math.abs(rolled) >= 50) { touch(rolled > 0 ? CW : CCW); rolled = 0; }
}, {passive: false});
$("cw").onclick = () => touch(CW);
$("ccw").onclick = () => touch(CCW);
$("confirm").onclick = () => touch(PUSH);
$("back").onclick = () => touch(BACK);
$("oled").onclick = () => knob.focus();
$("panel").addEventListener("keydown", e => {
  const event = {ArrowRight: CW, ArrowDown: CW, ArrowLeft: CCW, ArrowUp: CCW, Backspace: BACK, Escape: BACK}[e.key];
  if (event && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); touch(event); }
});

const SHOTS = [
  [0, "Audio", "Pick a source, pick an output, press. The cable is in."],
  [1, "Levels", "Every input and output with its meter, level and mute."],
  [2, "Scenes", "Save the whole setup on eight pads and load it back."],
  [3, "MIDI", "Send a keyboard to a synth without a computer."],
  [4, "Check", "When there is no sound, it says why and how to fix it."],
  [5, "System", "Network, USB host, audio mode, display and diagnostics."]];

Promise.all([unpack("bitmaps"), unpack("moments")]).then(([pixels, rest]) => {
  bitmaps = new Uint8Array(pixels);
  graph = JSON.parse(new TextDecoder().decode(rest));
  reset(false);
  show(live());
  graph.tours.forEach(([name, silent, steps]) => {
    const button = Object.assign(document.createElement("button"), {textContent: name, ariaPressed: "false"});
    button.onclick = () => play(button, silent, steps);
    $("tours").append(button);
  });
  for (const [place, name, says] of SHOTS) {
    const item = document.createElement("li"), button = document.createElement("button");
    const canvas = Object.assign(document.createElement("canvas"), {width: 512, height: 256});
    const node = graph.nodes[graph.places[place]][PUSH];
    canvas.ariaHidden = "true";
    draw(canvas, node, 0);
    button.append(canvas, Object.assign(document.createElement("strong"), {textContent: name}),
                  Object.assign(document.createElement("span"), {textContent: says}));
    button.onclick = () => {
      stop(); reset(false); show(node);
      $("note").textContent = hint;
      $("panel").scrollIntoView({block: "center"});
      knob.focus({preventScroll: true});
    };
    item.append(button);
    $("shots").append(item);
  }
  setInterval(() => { if (!calm.matches && !document.hidden) draw($("oled"), at, ++phase); }, 140);
}).catch(() => $("note").textContent = "This browser cannot run the panel. The guide has pictures of every screen.");

// Where the sound goes in each audio mode.
const MODES = [
  ["All outputs", ["host", "dac", "rtp", "link"],
   "Listen here and record there at the same time. The Pi keeps its own clock, so it plays on when the host is unplugged."],
  ["USB host only", ["host"], "Record and play over USB. The Pi follows the host's clock and does not resample the link."],
  ["DAC only", ["dac", "rtp", "link"], "No computer over USB: your gear plays through the Pi's own line output and, if you want, the network."]];
let mode = 0;
function wires() {
  const rig = $("rig"), svg = rig.querySelector("svg"), base = rig.getBoundingClientRect(), pi = $("pi").getBoundingClientRect();
  const first = rig.querySelector("[data-in]").getBoundingClientRect(), across = first.right <= pi.left;
  const spot = (box, after) => across
    ? [(after ? box.right : box.left) - base.left, box.top + box.height / 2 - base.top]
    : [box.left + box.width / 2 - base.left, (after ? box.bottom : box.top) - base.top];
  let paths = "";
  const wire = (a, b, off) => {
    const bend = across ? (b[0] - a[0]) / 2 : (b[1] - a[1]) / 2;
    const [p, q] = across ? [[a[0] + bend, a[1]], [b[0] - bend, b[1]]] : [[a[0], a[1] + bend], [b[0], b[1] - bend]];
    for (const kind of ["", "flow "]) paths += `<path class="${kind}${off ? "off" : ""}" d="M${a}C${p} ${q} ${b}"/>`;
  };
  rig.querySelectorAll("[data-in]").forEach(li => wire(spot(li.getBoundingClientRect(), true), spot(pi, false)));
  const ends = [...rig.querySelectorAll("[data-out]")].map(li => {
    const off = !MODES[mode][1].includes(li.dataset.out);
    li.classList.toggle("off", off);
    return [li, off];
  });
  for (const [li, off] of ends.sort((a, b) => b[1] - a[1])) wire(spot(pi, true), spot(li.getBoundingClientRect(), false), off);
  svg.innerHTML = paths;
}
MODES.forEach(([name], n) => {
  const button = Object.assign(document.createElement("button"), {textContent: name});
  button.onclick = () => choose(n);
  $("mode").append(button);
});
function choose(n) {
  mode = n;
  $("means").textContent = MODES[n][2];
  [...$("mode").children].forEach((b, i) => b.ariaPressed = String(i === n));
  wires();
}
choose(0);
const sized = new ResizeObserver(wires);
sized.observe($("rig"));

const film = document.querySelector("#film video"), start = document.querySelector("#film button");
if (film) {
  // The player's own controls would cover the button, so they come with the film.
  start.hidden = false;
  film.controls = false;
  start.onclick = () => { film.controls = true; start.hidden = true; film.focus(); film.play(); };
  film.onclick = () => { if (!start.hidden) start.click(); };  // the picture is a button too
}
}
