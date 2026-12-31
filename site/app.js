// Draws the interactive pictures from data.js. Every number comes from the saved result files.
"use strict";
const $ = s => document.querySelector(s), D = window.DATA;
const pct = (x, d = 1) => (100 * x).toFixed(d) + "%", num = n => n.toLocaleString("en-GB");
const cap = s => s[0].toUpperCase() + s.slice(1);
function el(tag, attrs, parent, text) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text !== undefined) e.textContent = text;
  if (parent) parent.append(e);
  return e;
}
function clear(svg, w, h) { svg.replaceChildren(); svg.setAttribute("viewBox", `0 0 ${w} ${h}`); svg.style.height = h + "px"; }

/* 1. One hundred real trials */
const stage = $(".stage"), lanesSvg = $("#lanes"), T = D.trials, LAST = Math.ceil(Math.max(...T.map(t => t.years)));
const isStopped = t => t.status !== "completed", isPicked = t => t.reasons.includes(reason), calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const shuffled = T.map((_, i) => i);
const grouped = [...shuffled].sort((a, b) => isStopped(T[b]) - isStopped(T[a]) || T[b].years - T[a].years);
let reason = "slow recruitment", clock = null, playing = 0;
let step = 0, order = shuffled, lanes = [], size = {}, current = null, guess = 50;

function drawLanes() {
  const w = lanesSvg.clientWidth, h = lanesSvg.clientHeight;
  if (!w || !h) return;
  const animate = !lanes.length;
  size = { top: 24, gap: (h - 34) / T.length, x: y => 8 + y / LAST * (w - 16) };
  lanesSvg.replaceChildren(); lanesSvg.setAttribute("viewBox", `0 0 ${w} ${h}`);
  for (let y = 0; y <= LAST; y += 5) {
    el("line", { class: "tick", x1: size.x(y), x2: size.x(y), y1: 20, y2: h }, lanesSvg);
    el("text", { x: size.x(y) + (y ? 0 : -6), y: 13, "text-anchor": y ? "middle" : "start" }, lanesSvg, y ? `${y} years` : "Start");
  }
  lanes = T.map((t, i) => {
    const g = el("g", { class: `lane ${isStopped(t) ? "stopped" : "completed"} ${t.status}${isPicked(t) ? " picked" : ""}` }, lanesSvg);
    const x0 = size.x(0), x1 = size.x(t.years), r = Math.min(3, size.gap * .42);
    if (t.status === "withdrawn") el("circle", { cx: x0, cy: 0, r }, g);
    else {
      const run = el("line", { class: "run", x1: 0, x2: x1 - x0, y1: 0, y2: 0 }, el("g", { transform: `translate(${x0})` }, g));
      if (animate) run.style.animationDelay = i * 6 + "ms"; else run.style.animation = "none";
      el("line", { class: "end", x1, x2: x1, y1: -r - 1, y2: r + 1 }, g);
    }
    return g;
  });
  el("line", { id: "now", y1: 20, y2: h }, lanesSvg);
  const count = T.filter(isStopped).length;
  for (const [text, row, css] of [[`Stopped early: ${count}`, 2.6, "is-stopped"], [`Completed: ${T.length - count}`, T.length - 1, ""]])
    el("text", { class: "group-name " + css, x: w - 8, y: size.top + row * size.gap, "text-anchor": "end" }, lanesSvg, text);
  place();
}
// The magnifier: lines within reach of the chosen one move apart, the rest stay put.
let lens = false;
function spread(y) {
  if (!lens || current === null) return y;
  const centre = (order.indexOf(current) + .5) * size.gap, edge = y < centre ? centre : T.length * size.gap - centre;
  const reach = Math.min(95, size.gap * 18, edge), d = (y - centre) / reach;      // never past the first or last line
  return Math.abs(d) >= 1 ? y : centre + reach * 5 * d / (4 * Math.abs(d) + 1);
}
function setLens(on) { lens = on; stage.classList.toggle("lens", on); place(); }
function place() {
  order.forEach((i, row) => {
    lanes[i].style.transform = `translateY(${size.top + spread((row + .5) * size.gap)}px)`;
    lanes[i].style.transitionDelay = row * 3 + "ms";
    lanes[i].classList.toggle("guessed", row < guess);
    lanes[i].classList.toggle("on", i === current);
  });
}
function setStep(n) {
  if (n === step) return;
  if (n !== 1) setClock(null);
  lens = false; stage.classList.remove("lens");
  step = n; stage.dataset.step = n; order = n ? grouped : shuffled; place();
  if (current !== null) show(current);
}
function show(i) {
  current = i;
  lanes.forEach((g, k) => g.classList.toggle("on", k === i));
  const t = T[i], link = document.createElement("a");
  link.href = "https://clinicaltrials.gov/study/" + t.id; link.textContent = t.id; link.target = "_blank"; link.rel = "noopener";
  $("#title").textContent = t.title;
  if (!step) $("#facts").replaceChildren(`Started ${t.start}. `, link);     // do not give the answer away
  else {
    const how = { completed: `completed after ${t.years.toFixed(1)} years`, terminated: `stopped early after ${t.years.toFixed(1)} years`,
                  withdrawn: "withdrawn before anyone joined" }[t.status];
    const why = isStopped(t) ? (t.words ? ` The sponsor wrote: “${t.words.length > 150 ? t.words.slice(0, 147).trimEnd() + "..." : t.words}”` : " The sponsor gave no reason.") : "";
    $("#facts").replaceChildren(`Started ${t.start}, ${how}. `, link, why);
  }
}
const pick = e => {
  const y = e.clientY - lanesSvg.getBoundingClientRect().top, row = Math.floor((y - size.top) / size.gap);
  if (row >= 0 && row < T.length && (order[row] !== current || !lens)) { show(order[row]); setLens(true); }
};
lanesSvg.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") setLens(false); });
lanesSvg.addEventListener("pointermove", pick); lanesSvg.addEventListener("pointerdown", pick);
const move = by => {
  // Move among the trials this step is about.
  const pool = order.filter(i => step === 2 ? T[i].status === "withdrawn" : step === 3 ? isPicked(T[i]) : true);
  const at = pool.indexOf(current);
  show(pool[at < 0 ? 0 : (at + by + pool.length) % pool.length]); setLens(true);
};
$("#next").onclick = () => move(1); $("#previous").onclick = () => move(-1);
const slider = $("#guess");
slider.oninput = () => { guess = +slider.value; $("#guess-out").textContent = guess; place(); };
$("#reveal").onclick = () => {
  const real = T.filter(isStopped).length, off = guess - real;
  $("#feedback").textContent = `You guessed ${guess}. ` + (off === 0 ? "Exactly right." : Math.abs(off) <= 5 ? "Very close." : off > 0 ? "Fewer than you thought." : "More than you thought.");
  $("#answer").scrollIntoView({ behavior: calm() ? "auto" : "smooth", block: innerWidth > 820 ? "center" : "start" });
};

// The clock. null means it is off and every line is shown in full.
const clockSlider = $("#clock"), playButton = $("#play");
clockSlider.max = clockSlider.value = LAST;
function setClock(years) {
  if (years === null) { stopClock(); clockSlider.value = LAST; $("#clock-text").textContent = ""; }
  if (years === null && clock === null) return;
  clock = years; stage.classList.toggle("timing", years !== null);
  let over = 0, early = 0;
  lanes.forEach((g, i) => {
    const t = T[i], done = years === null || t.years <= years, run = g.querySelector(".run");
    g.classList.toggle("over", done);
    if (run) { run.style.animation = "none"; run.style.transform = done ? "" : `scaleX(${years / t.years})`; }
    if (done) { over++; early += isStopped(t); }
  });
  if (years === null) return;
  const x = size.x(years); $("#now").setAttribute("x1", x); $("#now").setAttribute("x2", x);
  clockSlider.value = years; clockSlider.setAttribute("aria-valuetext", years.toFixed(1) + " years");
  $("#clock-text").textContent = `After ${years.toFixed(1)} years, ${early} had stopped early, ${over - early} were completed and ${T.length - over} were still running.`;
}
function stopClock() { cancelAnimationFrame(playing); playing = 0; playButton.textContent = "Play"; }
playButton.onclick = () => {
  if (playing) return stopClock();
  let years = clock === null || clock >= LAST ? 0 : clock, before = null;
  playButton.textContent = "Pause";
  const tick = now => {
    if (before === null) before = now;
    const passed = now - before;
    if (!calm() || passed > 700) { years = Math.min(LAST, years + (calm() ? 1 : passed / 1000 * 1.5)); before = now; setClock(years); }
    if (years >= LAST) stopClock(); else playing = requestAnimationFrame(tick);
  };
  setClock(years); playing = requestAnimationFrame(tick);
};
clockSlider.oninput = () => { stopClock(); setClock(+clockSlider.value); };

// Light up the trials that gave one reason.
const stoppedCount = T.filter(isStopped).length;
for (const [name] of D.reasons.all) {
  const n = T.filter(t => t.reasons.includes(name)).length;
  if (!n) continue;
  const label = document.createElement("label"), input = document.createElement("input"), span = document.createElement("span");
  Object.assign(input, { type: "radio", name: "reason", value: name, checked: name === reason });
  span.textContent = cap(name); label.append(input, span); $("#reason-choice").append(label);
  input.onchange = () => { reason = name; lanes.forEach((g, i) => g.classList.toggle("picked", isPicked(T[i]))); reasonText(); move(0); };
}
function reasonText() {
  const n = T.filter(isPicked).length, share = D.reasons.all.find(r => r[0] === reason)[1];
  $("#reason-text").textContent = `${cap(reason)}: ${n} of these ${stoppedCount}, and ${pct(share)} of all stopped trials.`;
}
reasonText();
const steps = [...document.querySelectorAll(".step")];
function onScroll() {
  const phone = innerWidth <= 820, mark = innerHeight * (phone ? .8 : .55);
  let n = 0; steps.forEach((s, i) => { if (s.getBoundingClientRect().top < mark) n = i; });
  setStep(n);
}
addEventListener("scroll", onScroll, { passive: true });

/* 2. Reasons */
let cut = "all";
const reasonsSvg = $("#reasons"), names = D.reasons.all.map(r => r[0]);
function drawReasons() {
  const w = reasonsSvg.clientWidth, narrow = w < 620, row = narrow ? 50 : 36, left = narrow ? 0 : 230, right = narrow ? 4 : 64;
  const scale = v => v / .55 * (w - left - right);
  const fresh = reasonsSvg.dataset.w !== String(w);
  if (fresh) {
    clear(reasonsSvg, w, names.length * row + 4); reasonsSvg.dataset.w = w;
    names.forEach((n, i) => {
      const g = el("g", { transform: `translate(0 ${i * row})`, "data-name": n }, reasonsSvg), y = narrow ? 22 : 8;
      el("text", { class: "strong", x: narrow ? 0 : left - 12, y: narrow ? 14 : 23, "text-anchor": narrow ? "start" : "end" }, g, cap(n));
      el("rect", { class: "move bar", x: left, y, height: 20, width: 0, fill: "var(--violet)", rx: 2 }, g);
      el("line", { class: "move range", y1: y + 10, y2: y + 10, stroke: "var(--ink)", "stroke-width": 1.5 }, g);
      el("line", { class: "all", y1: y - 3, y2: y + 23, stroke: "var(--stop)", "stroke-width": 2.5 }, g);
      el("text", { class: "value strong", x: w, y: narrow ? 14 : y + 15, "text-anchor": "end" }, g);
    });
  }
  const all = Object.fromEntries(D.reasons.all.map(r => [r[0], r[1]]));
  for (const [n, share, low, high] of D.reasons[cut]) {
    const g = reasonsSvg.querySelector(`[data-name="${n}"]`), q = c => g.querySelector(c);
    q(".bar").style.width = Math.max(1, scale(share)) + "px";
    q(".range").setAttribute("x1", left + scale(low)); q(".range").setAttribute("x2", left + scale(high));
    q(".all").setAttribute("x1", left + scale(all[n])); q(".all").setAttribute("x2", left + scale(all[n]));
    q(".all").style.opacity = cut === "all" ? 0 : 1;
    q(".value").textContent = pct(share);
  }
  $("#reasons-key").textContent = cut === "all" ? "Thin line: 95% interval." : "Thin line: 95% interval. Pink mark: all stopped trials.";
}
document.querySelectorAll("[name=cut]").forEach(r => r.onchange = () => { cut = r.value; drawReasons(); });

/* 3. Every trial as a dot */
const dotsSvg = $("#dots"), ALL = D.cube.reduce((a, c) => a + c[3], 0);
function drawDots(n, k) {
  const w = dotsSvg.clientWidth, h = dotsSvg.clientHeight;
  if (!w || !h) return;
  let gap = Math.sqrt(w * h / ALL);
  while (Math.floor(w / gap) * Math.floor(h / gap) < ALL) gap *= .998;
  const across = Math.floor(w / gap);
  dotsSvg.setAttribute("viewBox", `0 0 ${w} ${h}`);
  const g = dotsSvg.querySelector("g") || el("g", {}, dotsSvg);
  g.replaceChildren();
  // Under 30 trials the outcome is not coloured, because the share would mislead.
  const parts = n < 30 ? [["d-few", 0, n], ["d-rest", n, ALL]] : [["d-stop", 0, k], ["d-done", k, n], ["d-rest", n, ALL]];
  for (const [css, from, to] of parts) {
    // One path per row, so rows can travel to their place one after another.
    for (let i = from; i < to;) {
      const row = Math.floor(i / across), end = Math.min(to, (row + 1) * across);
      let d = "";
      for (; i < end; i++) d += `M${((i % across + .5) * gap).toFixed(1)} ${((row + .5) * gap).toFixed(1)}h0`;
      const path = el("path", { class: css, d, "stroke-width": (gap * .68).toFixed(2) }, g);
      path.style.setProperty("--x", (row % 2 ? 1 : -1) * w * .12 + "px");
      path.style.setProperty("--y", (css === "d-rest" ? -.15 : .45) * h + "px");
      path.style.animationDelay = row * 4 + "ms";
    }
  }
}

/* Compare groups */
const groupSvg = $("#group"), selects = ["phase", "sponsor", "cancer"].map(k => $("#pick-" + k));
selects.forEach((s, i) => { D.levels[i].forEach((n, k) => s.add(new Option(n, k))); s.onchange = drawGroup; });
function wilson(k, n) {
  const z = 1.959964, p = k / n, d = 1 + z * z / n, m = (p + z * z / (2 * n)) / d, h = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d;
  return [m - h, m + h];
}
function drawGroup() {
  const w = groupSvg.clientWidth, x = v => 6 + v / .8 * (w - 24);
  if (groupSvg.dataset.w !== String(w)) {
    clear(groupSvg, w, 128); groupSvg.dataset.w = w;
    for (let v = 0; v <= .8001; v += .2) {
      el("line", { class: "tick", x1: x(v), x2: x(v), y1: 34, y2: 100 }, groupSvg);
      el("text", { x: x(v), y: 120, "text-anchor": v ? "middle" : "start" }, groupSvg, pct(v, 0));
    }
    el("rect", { id: "band", class: "move", y: 52, height: 30, x: 0, fill: "var(--violet)", opacity: .28 }, groupSvg);
    el("line", { x1: x(D.overall), x2: x(D.overall), y1: 26, y2: 100, stroke: "var(--ink)", "stroke-width": 2 }, groupSvg);
    el("text", { class: "strong", x: x(D.overall), y: 18, "text-anchor": "middle" }, groupSvg, `All trials ${pct(D.overall)}`);
    el("circle", { id: "dot", class: "move", cy: 67, cx: 0, r: 10, fill: "var(--violet)", stroke: "var(--paper)", "stroke-width": 2 }, groupSvg);
  }
  const want = selects.map(s => s.value === "" ? null : +s.value);
  let n = 0, k = 0;
  for (const c of D.cube) if (want.every((v, i) => v === null || c[i] === v)) { n += c[3]; k += c[4]; }
  const key = [n, k, dotsSvg.clientWidth, dotsSvg.clientHeight].join();
  if (dotsSvg.dataset.key !== key) { dotsSvg.dataset.key = key; drawDots(n, k); }
  const enough = n >= 30, [low, high] = n ? wilson(k, n) : [0, 0];
  $("#band").style.opacity = $("#dot").style.opacity = enough ? "" : 0;
  if (enough) {
    $("#band").style.x = x(low) + "px"; $("#band").style.width = x(high) - x(low) + "px"; $("#dot").style.cx = x(k / n) + "px";
  }
  $("#group-text").textContent = !n ? "No finished trials match. Choose a broader group."
    : !enough ? `Only ${n} finished ${n === 1 ? "trial matches" : "trials match"}. That is too few to show a share, so choose a broader group.`
    : `${pct(k / n)} of ${num(n)} trials stopped early. The 95% interval is ${pct(low)} to ${pct(high)}.`;
}
$("#surprise").onclick = () => {
  // Any mix with at least 30 trials, so there is always a share to show.
  const big = D.cube.filter(c => c[3] >= 30), c = big[Math.floor(Math.random() * big.length)];
  selects.forEach((s, i) => s.value = c[i]); drawGroup();
};
$("#clear").onclick = () => { selects.forEach(s => s.value = ""); drawGroup(); };

/* 4. You against the model. The model picks whichever trial it gave the higher risk. */
const ROUND = 10, scoreSvg = $("#score"), pairBox = $("#pair"), nextPair = $("#next-pair");
let round = 0, answers = [], opened = false;
const people = ["You", "Model"], tally = k => answers.filter(a => a[k]).length;
function drawScore() {
  const w = scoreSvg.clientWidth, r = Math.min(13, (w - 130) / ROUND / 2.6), x = i => 78 + (i + .5) * (w - 130) / ROUND;
  clear(scoreSvg, w, 84);
  people.forEach((name, k) => {
    const y = 20 + k * 42;
    el("text", { class: "strong", x: 0, y: y + 5, style: "font-size:16px" }, scoreSvg, name);
    for (let i = 0; i < ROUND; i++) {
      const a = answers[i], cx = x(i);
      if (!a) el("circle", { class: "slot", cx, cy: y, r }, scoreSvg);
      else if (a[k]) el("circle", { class: "right", cx, cy: y, r }, scoreSvg);
      else el("path", { class: "wrong", d: `M${cx - r * .7} ${y - r * .7}l${r * 1.4} ${r * 1.4}m0 ${-r * 1.4}l${-r * 1.4} ${r * 1.4}` }, scoreSvg);
    }
    el("text", { class: "strong", x: w, y: y + 6, "text-anchor": "end", style: "font-size:18px" }, scoreSvg, tally(k));
  });
}
function drawPair() {
  const pair = D.pairs[round % D.pairs.length];
  pairBox.replaceChildren(...pair.map((t, i) => {
    const b = document.createElement("button"), title = document.createElement("strong"), facts = document.createElement("span");
    b.type = "button"; b.className = "trial"; title.textContent = t.title; facts.className = "facts";
    facts.textContent = [`${t.phase}, started ${t.start}.`, `Run by: ${t.sponsor.toLowerCase()}.`, `Cancer type: ${t.cancer.toLowerCase()}.`,
      (t.arms ? `${t.arms} ${t.arms === 1 ? "group" : "groups"} of patients planned, ` : "") + `${t.criteria} entry rules.`].join(" ");
    b.append(title, facts); const svg = el("svg", { "aria-hidden": "true" }, b);
    el("line", { class: "path", x1: 2, x2: "100%", y1: 16, y2: 16 }, svg);
    b.onclick = () => answer(i);
    return b;
  }));
  $("#game-text").textContent = `Pair ${answers.length + 1} of ${ROUND}. Which one stopped early?`;
  nextPair.hidden = true; opened = false;
}
function answer(i) {
  if (opened) return;
  opened = true;
  const pair = D.pairs[round % D.pairs.length], model = pair[0].risk > pair[1].risk ? 0 : 1;
  const you = pair[i].stopped === 1, it = pair[model].stopped === 1, long = Math.max(pair[0].years, pair[1].years, 1);
  [...pairBox.children].forEach((b, k) => {
    const t = pair[k], svg = b.querySelector("svg"), w = svg.clientWidth, x = Math.max(3, t.years / long * (w - 6));
    b.setAttribute("aria-disabled", "true"); b.classList.toggle("chosen", k === i); b.classList.toggle("was-stopped", t.stopped === 1);
    el("line", { class: "life", x1: 0, x2: x, y1: 16, y2: 16 }, svg);
    if (t.stopped) el("line", { class: "cut", x1: x, x2: x, y1: 4, y2: 28 }, svg);
    el("text", { class: "verdict", x: 0, y: 50 }, svg, !t.stopped ? `Completed after ${t.years.toFixed(1)} years` : t.years ? `Stopped early after ${t.years.toFixed(1)} years` : "Withdrawn before anyone joined");
  });
  answers.push([you, it]); round++; drawScore();
  const line = you && it ? "You were both right." : you ? "You were right. The model picked the other one." : it ? "The model was right this time." : "Neither of you got it.";
  const done = answers.length === ROUND;
  $("#game-text").textContent = !done ? line
    : `${line} Final score: you ${tally(0)}, model ${tally(1)}. Over all such pairs in the test data the model picks right ${pct(D.auc)} of the time. Guessing gets 50%.`;
  nextPair.textContent = done ? "Play again" : "Next pair"; nextPair.hidden = false; nextPair.focus({ preventScroll: true });
  nextPair.scrollIntoView({ block: "nearest", behavior: calm() ? "auto" : "smooth" });
}
nextPair.onclick = () => {
  if (answers.length === ROUND) { answers = []; drawScore(); }
  drawPair(); pairBox.firstChild.focus({ preventScroll: true });
  pairBox.scrollIntoView({ block: "nearest", behavior: calm() ? "auto" : "smooth" });
};
round = Math.floor(Math.random() * D.pairs.length);
drawPair();

/* 5. Riskiest trials first */
const riskSvg = $("#risk"), risk = $("#risk-slider");
function drawRisk() {
  const w = riskSvg.clientWidth, h = 280, at = +risk.value, x = v => 44 + (v - 5) / 95 * (w - 60), y = v => 244 - (v - .3) / .25 * 220;
  if (riskSvg.dataset.w !== String(w)) {
    clear(riskSvg, w, h); riskSvg.dataset.w = w;
    for (const v of [.3, .4, .5]) {
      el("line", { class: "tick", x1: 44, x2: w - 16, y1: y(v), y2: y(v) }, riskSvg);
      el("text", { x: 38, y: y(v) + 4, "text-anchor": "end" }, riskSvg, pct(v, 0));
    }
    for (const v of [5, 25, 50, 75, 100]) el("text", { x: x(v), y: 268, "text-anchor": v === 100 ? "end" : "middle" }, riskSvg, v === 100 ? "All trials" : v + "%");
    el("line", { x1: 44, x2: w - 16, y1: y(D.testBase), y2: y(D.testBase), stroke: "var(--ink)", "stroke-width": 2 }, riskSvg);
    el("text", { class: "strong", x: w - 16, y: y(D.testBase) + 20, "text-anchor": "end" }, riskSvg, `Average ${pct(D.testBase)}`);
    el("polyline", { points: D.risk.map(r => `${x(r[0])},${y(r[2] / r[1])}`).join(" "), fill: "none", stroke: "var(--stop)", "stroke-width": 3, "stroke-linejoin": "round" }, riskSvg);
    el("line", { id: "risk-line", stroke: "var(--stop)", "stroke-width": 1.5, y1: 20, y2: 244 }, riskSvg);
    el("circle", { id: "risk-dot", r: 9, fill: "var(--stop)", stroke: "var(--paper)", "stroke-width": 2 }, riskSvg);
  }
  const [, n, k] = D.risk.find(r => r[0] === at);
  $("#risk-line").setAttribute("x1", x(at)); $("#risk-line").setAttribute("x2", x(at));
  $("#risk-dot").setAttribute("cx", x(at)); $("#risk-dot").setAttribute("cy", y(k / n));
  risk.setAttribute("aria-valuetext", at + "%");
  $("#risk-text").textContent = at === 100 ? `Across all ${num(n)} test trials, ${pct(k / n)} stopped early.`
    : `Of the ${at}% ranked riskiest, ${num(k)} of ${num(n)} stopped early. That is ${pct(k / n)}, against ${pct(D.testBase)} of all test trials.`;
}
risk.oninput = drawRisk;
riskSvg.addEventListener("pointermove", e => {
  const b = riskSvg.getBoundingClientRect(), v = 5 * Math.round((5 + (e.clientX - b.left - 44) / (b.width - 60) * 95) / 5);
  if (v >= 5 && v <= 100 && v !== +risk.value) { risk.value = v; drawRisk(); }
});

/* Dark mode: follows the device until the visitor chooses. */
const themeButton = $("#theme"), root = document.documentElement;
const label = () => { themeButton.querySelector("span").textContent = root.dataset.theme === "dark" ? "Light mode" : "Dark mode"; };
themeButton.onclick = () => {
  const next = root.dataset.theme === "dark" ? "light" : "dark";
  const apply = () => { root.dataset.theme = next; label(); };
  try { localStorage.setItem("theme", next); } catch (e) { /* the choice just is not remembered */ }
  if (document.startViewTransition && !calm()) document.startViewTransition(apply); else apply();
};
label();

let width = 0, height = 0;
function drawAll() {
  const w = lanesSvg.clientWidth, h = lanesSvg.clientHeight;
  if (w !== width || Math.abs(h - height) > 1) { width = w; height = h; drawLanes(); if (clock !== null) setClock(clock); }
  drawReasons(); drawGroup(); drawScore(); drawRisk(); onScroll();
}
drawAll();
addEventListener("resize", drawAll);
