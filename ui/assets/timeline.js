// Follows the video player on the page. Mounted twice: as the timeline ("bar") and as the decision "list".
const cleanups = new WeakMap();
const TEXT = { IN: "IN", OUT: "OUT", "TURNED BACK": "Turned back", "WENT AROUND": "Passed beside the line" };

export default function ({ data, parentElement: root }) {
  cleanups.get(root)?.();
  const $ = (selector) => root.querySelector(selector);
  const { duration, decisions, people, part } = data;
  $(".bar").hidden = part !== "bar";
  $(".list").hidden = part !== "list";
  const slider = $("input"), marks = $(".marks"), list = $("ol");
  const kind = (d) => (d.kind === "IN" || d.kind === "OUT" ? d.kind : "no");
  const video = () => document.querySelector(".st-key-result_video video");
  const seek = (time) => {
    const v = video();
    if (!v) return;
    const go = () => { v.currentTime = Math.max(0, Math.min(time, duration - 0.05)); };
    // Streamlit sets the position to 0 once a video has loaded, so an early click has to wait for that.
    if (v.readyState > 0) go();
    else v.addEventListener("loadedmetadata", () => setTimeout(go), { once: true });
  };

  slider.max = duration;
  const peak = Math.max(1, ...people);
  const points = people.map((n, i) => `${(i / Math.max(1, people.length - 1)) * 1000},${58 - (n / peak) * 52}`);
  $("path").setAttribute("d", `M0,60L${points.join("L")}L1000,60Z`);
  $(".legend").textContent = `Grey area: people in view, up to ${peak} at once.`;
  $(".none").hidden = decisions.length > 0;
  marks.replaceChildren(); list.replaceChildren();
  const rows = decisions.map((d) => {
    const mark = document.createElement("div");
    mark.className = `mark ${kind(d)}`;
    mark.style.left = `${(d.time / duration) * 100}%`;
    marks.append(mark);
    const row = document.createElement("li"), button = document.createElement("button");
    row.className = kind(d);
    const time = document.createElement("span"), what = document.createElement("b"), who = document.createElement("small");
    time.textContent = `${d.time.toFixed(1)} s`; what.textContent = TEXT[d.kind]; who.textContent = `ID ${d.id}`;
    button.append(time, what, who);
    button.onclick = () => { seek(d.time - 1); video()?.scrollIntoView({ block: "nearest", behavior: "smooth" }); video()?.play(); };
    row.append(button); list.append(row);
    return row;
  });

  slider.oninput = () => { seek(Number(slider.value)); show(Number(slider.value)); };

  function show(time) {
    $(".clock").textContent = `${time.toFixed(1)} s`;
    for (const name of ["IN", "OUT"]) {
      $(`.${name.toLowerCase()} b`).textContent = decisions.filter((d) => d.kind === name && d.time <= time + 0.001).length;
    }
    $(".playhead").style.left = `${Math.min(1, time / duration) * 100}%`;
    rows.forEach((row, i) => row.classList.toggle("on", Math.abs(decisions[i].time - time) < 0.5));
  }

  let frame, last = -1;
  const follow = () => {
    const v = video();
    if (v && v.currentTime !== last) { last = v.currentTime; slider.value = last; show(last); }
    frame = requestAnimationFrame(follow);
  };
  show(0); follow();
  const stop = () => cancelAnimationFrame(frame);
  cleanups.set(root, stop);
  return stop;
}
