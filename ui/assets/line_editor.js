// Drag A, B or the whole line on the first frame. Sends {line, entry} to Python when released.
const editors = new WeakMap();

export default function ({ data, parentElement, setTriggerValue }) {
  let editor = editors.get(parentElement);
  if (!editor) {
    editor = createEditor(parentElement);
    editors.set(parentElement, editor);
  }
  editor.send = (value) => setTriggerValue("moved", value);
  editor.load(data);
}

function createEditor(root) {
  const $ = (selector) => root.querySelector(selector);
  const svg = $("svg"), handles = [...root.querySelectorAll(".handle")];
  const state = { line: [0, 0, 1, 1], entry: "", width: 1, height: 1, margin: 0, drag: null };
  const editor = { send: () => {}, load };

  function load(data) {
    if (state.drag) return;
    Object.assign(state, { line: [...data.line], entry: data.entry, width: data.width, height: data.height, margin: data.margin });
    if ($("img").src !== data.image) $("img").src = data.image;
    svg.setAttribute("viewBox", `0 0 ${data.width} ${data.height}`);
    draw();
  }

  // Same rule as CountingLine.entry_normal in counter/line_counter.py.
  function entryNormal() {
    const [ax, ay, bx, by] = state.line, length = Math.hypot(bx - ax, by - ay) || 1;
    let nx = -(by - ay) / length, ny = (bx - ax) / length;
    if ((Math.abs(ny) >= Math.abs(nx) ? ny : nx) < 0) { nx = -nx; ny = -ny; }
    return state.entry === "Up / Left" ? [-nx, -ny] : [nx, ny];
  }

  // The picture is shrunk on phones; enlarge the controls so they stay easy to touch.
  const controlScale = () => Math.max(1, 0.64 / (svg.getScreenCTM()?.a || 1));

  function draw() {
    const [ax, ay, bx, by] = state.line, [nx, ny] = entryNormal(), m = state.margin, size = controlScale();
    for (const name of [".edge", ".line", ".grab"]) {
      Object.entries({ x1: ax, y1: ay, x2: bx, y2: by }).forEach(([k, v]) => $(name).setAttribute(k, v));
    }
    $(".band").setAttribute("points", [[ax, ay, 1], [bx, by, 1], [bx, by, -1], [ax, ay, -1]]
      .map(([x, y, s]) => `${x + nx * m * s},${y + ny * m * s}`).join(" "));
    [[ax, ay, "A"], [bx, by, "B"]].forEach(([x, y, name], i) => {
      handles[i].setAttribute("transform", `translate(${x} ${y}) scale(${size})`);
      handles[i].setAttribute("aria-label", `Point ${name}: ${x}, ${y}. Use the arrow keys to move it.`);
      handles[i].querySelector("text").textContent = name;
    });
    const mx = (ax + bx) / 2, my = (ay + by) / 2, tx = mx + nx * 74 * size, ty = my + ny * 74 * size;
    $(".shaft").setAttribute("d", `M${mx} ${my}L${tx} ${ty}`);
    $(".tag").setAttribute("transform", `translate(${tx} ${ty}) scale(${size})`);
    const label = $(".flip text");
    const horizontal = Math.abs(nx) > Math.abs(ny);
    label.textContent = "IN " + (horizontal ? (nx > 0 ? "→" : "←") : (ny > 0 ? "↓" : "↑"));
  }

  const clamp = (v, max) => Math.round(Math.min(Math.max(v, 0), max - 1));
  const toImage = (event) => new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM().inverse());
  const commit = () => editor.send({ line: state.line, entry: state.entry });
  const longEnough = ([ax, ay, bx, by]) => Math.hypot(bx - ax, by - ay) >= 20;

  function moveBy(part, dx, dy, from) {
    const next = [...from];
    const indexes = part === "line" ? [0, 2] : [part * 2];
    if (part === "line") { // keep the whole line inside the picture
      dx = Math.min(Math.max(dx, -Math.min(from[0], from[2])), state.width - 1 - Math.max(from[0], from[2]));
      dy = Math.min(Math.max(dy, -Math.min(from[1], from[3])), state.height - 1 - Math.max(from[1], from[3]));
    }
    for (const i of indexes) {
      next[i] = clamp(from[i] + dx, state.width);
      next[i + 1] = clamp(from[i + 1] + dy, state.height);
    }
    if (longEnough(next)) { state.line = next; draw(); }
  }

  function draggable(element, part) {
    element.addEventListener("pointerdown", (event) => {
      event.preventDefault();
      element.setPointerCapture(event.pointerId);
      state.drag = { part, start: toImage(event), from: [...state.line] };
    });
    element.addEventListener("pointermove", (event) => {
      if (!state.drag) return;
      const p = toImage(event);
      moveBy(part, p.x - state.drag.start.x, p.y - state.drag.start.y, state.drag.from);
    });
    const end = () => {
      if (!state.drag) return;
      const changed = state.drag.from.some((v, i) => v !== state.line[i]);
      state.drag = null;
      if (changed) commit();
    };
    element.addEventListener("pointerup", end);
    element.addEventListener("pointercancel", end);
  }

  draggable($(".grab"), "line");
  handles.forEach((handle, i) => {
    draggable(handle, i);
    handle.addEventListener("keydown", (event) => {
      const step = event.shiftKey ? 25 : 5;
      const move = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[event.key];
      if (!move) return;
      event.preventDefault();
      moveBy(i, ...move, state.line);
      clearTimeout(state.timer);
      state.timer = setTimeout(commit, 400);
    });
  });
  const flip = () => { state.entry = state.entry === "Up / Left" ? "Down / Right" : "Up / Left"; draw(); commit(); };
  $(".flip").addEventListener("click", flip);
  $(".flip").addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") { event.preventDefault(); flip(); }
  });
  new ResizeObserver(draw).observe(svg);
  return editor;
}
