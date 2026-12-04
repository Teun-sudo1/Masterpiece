"use strict";
// Playtime (play.html): "Older or newer?" and a jigsaw puzzle, made from the paintings on your PC
// (/api/games). Nothing here contacts a museum; only your best scores are kept. Needs shell.js.

const play = { paintings: [], best: {}, game: "older" };
const MIN_GAP = 5;                                   // never two paintings this close in time
const thumbOf = (name, large) => `/api/thumb?name=${encodeURIComponent(name)}${large ? "&size=large" : ""}`;
const clock = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
const any = (a) => a[Math.floor(Math.random() * a.length)];
function shuffle(a) {
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

async function saveScore(game, score) {
  try {
    const r = await api("/api/games", { game, score });
    play.best = r.all || play.best;
    return r;
  } catch { return { new: false, best: play.best[game] }; }
}

function pickGame(game, name) {
  play.game = game;
  for (const b of $("gamePick").querySelectorAll("button")) {
    const on = b.dataset.game === game;
    b.classList.toggle("on", on);
    b.setAttribute("aria-selected", String(on));
  }
  try { history.replaceState(null, "", `play.html#${game}`); } catch { /* fine */ }
  $("olderGame").hidden = $("puzzleGame").hidden = $("gameEmpty").hidden = true;
  stopTimer();
  if (game === "older") startOlder(); else startPuzzle(name);
}

function notEnough(text) {
  $("gameEmpty").hidden = false;
  $("gameEmpty").replaceChildren(el("h3", {}, "Not enough paintings yet"), el("p", { class: "muted" }, text),
    el("a", { class: "button", href: "/" }, "Search art"));
}

// ------------------------------------------------------------------ Older or newer?
const older = { streak: 0, used: new Set(), pair: null, busy: false };
// with a known year, and a picture without the label (it shows the year)
const dated = () => play.paintings.filter((p) => Number.isFinite(p.yearNum) && p.clean !== false);

function startOlder() {
  const list = dated();
  older.streak = 0;
  older.used = new Set();
  older.busy = false;
  if (list.length < 4 || !choosePair()) {
    return notEnough(`“Older or newer?” needs at least 4 paintings with a known year, made at different times. `
      + `You have ${list.length}. Add a few from Search art.`);
  }
  $("olderGame").hidden = false;
  $("olderOver").hidden = true;
  $("olderHelp").hidden = false;
  nextDuel();
}

// Easy first (far apart in time), closer together as your streak grows.
function choosePair() {
  const list = dated();
  const fresh = list.filter((p) => !older.used.has(p.name));
  const want = Math.max(MIN_GAP, 120 - older.streak * 12);
  let fallback = null;
  for (let t = 0; t < 300; t++) {
    const a = any(fresh.length >= 2 ? fresh : list);
    const b = any(fresh.length >= 2 && t < 200 ? fresh : list);
    const gap = Math.abs(a.yearNum - b.yearNum);
    if (a === b || gap < MIN_GAP) continue;
    if (gap >= want) return Math.random() < 0.5 ? [a, b] : [b, a];
    if (!fallback || gap > Math.abs(fallback[0].yearNum - fallback[1].yearNum)) fallback = [a, b];
  }
  return fallback;
}

function renderOlderScore() {
  $("olderStreak").textContent = String(older.streak);
  const b = play.best.older;
  $("olderBest").textContent = b == null ? "–" : String(b);
}

function duelCard(p, side) {
  return el("button", { type: "button", class: "duel-card", "data-side": String(side), onclick: () => answer(side) },
    el("span", { class: "duel-pic" }, el("img", { src: thumbOf(p.name, true), alt: p.title })),
    el("span", { class: "duel-text" },
      el("b", {}, p.title),
      el("span", {}, p.maker || "Unknown artist"),
      el("span", { class: "duel-year" }, "?")));
}

function nextDuel() {
  older.pair = choosePair();
  older.busy = false;
  renderOlderScore();
  if (!older.pair) return gameOverOlder();
  for (const p of older.pair) older.used.add(p.name);
  $("duel").replaceChildren(duelCard(older.pair[0], 0), el("span", { class: "duel-or" }, "or"), duelCard(older.pair[1], 1));
}

function answer(side) {
  if (older.busy || !older.pair || $("olderGame").hidden) return;
  older.busy = true;
  const [a, b] = older.pair;
  const right = a.yearNum < b.yearNum ? 0 : 1;
  const cards = $("duel").querySelectorAll(".duel-card");
  cards.forEach((c, i) => {
    const p = older.pair[i];
    c.querySelector(".duel-year").textContent = p.year || String(p.yearNum);
    c.classList.add(i === right ? "older" : "newer");
    c.disabled = true;
  });
  cards[side].classList.add(side === right ? "right" : "wrong");
  if (side === right) {
    older.streak += 1;
    renderOlderScore();
    setTimeout(nextDuel, 1400);
  } else {
    setTimeout(gameOverOlder, 1400);
  }
}

async function gameOverOlder() {
  const streak = older.streak;
  const r = streak ? await saveScore("older", streak) : { new: false };
  renderOlderScore();
  $("olderHelp").hidden = true;
  $("olderOver").hidden = false;
  $("olderOver").replaceChildren(
    el("p", {}, el("b", {}, streak === 1 ? "1 right in a row." : `${streak} right in a row.`),
      r.new ? " Your best yet!" : (play.best.older ? ` Your best is ${play.best.older}.` : "")),
    el("button", { type: "button", class: "primary", id: "olderAgain", onclick: startOlder }, "Play again"));
  $("olderAgain").focus();
}

// ------------------------------------------------------------------ Jigsaw puzzle
const puz = { n: 16, p: null, k: 4, placed: 0, start: 0, timer: null, sel: null, drag: null };

function stopTimer() {
  clearInterval(puz.timer);
  puz.timer = null;
}

function puzzlePool() {                               // not too long or too thin: pieces stay pieces
  return play.paintings.filter((p) => p.width && p.height && p.width / p.height > 0.45 && p.width / p.height < 2.4);
}

function startPuzzle(name) {
  if (!play.paintings.length) return notEnough("The jigsaw needs at least one painting. Add some from Search art.");
  const pool = puzzlePool().length ? puzzlePool() : play.paintings;
  const asked = name && play.paintings.find((p) => p.name === name);
  const others = pool.filter((p) => !puz.p || p.name !== puz.p.name);
  puz.p = asked || any(others.length ? others : pool);
  $("puzzleGame").hidden = false;
  buildPuzzle();
}

function buildPuzzle() {
  stopTimer();
  Object.assign(puz, { start: 0, placed: 0, sel: null, drag: null, k: Math.round(Math.sqrt(puz.n)) });
  for (const b of $("puzzleSize").querySelectorAll("button")) {
    const on = Number(b.dataset.n) === puz.n;
    b.classList.toggle("on", on);
    b.setAttribute("aria-checked", String(on));
  }
  const best = play.best[`puzzle-${puz.n}`];
  $("puzzleBest").textContent = best ? clock(best) : "–";
  $("puzzleTime").textContent = "0:00";
  $("puzzleOver").hidden = true;
  $("puzzleTitle").textContent = puz.p.title || "Jigsaw puzzle";
  $("puzzleTitle").title = [puz.p.title, puz.p.maker, puz.p.year].filter(Boolean).join(" · ");

  const url = thumbOf(puz.p.name, true), k = puz.k, board = $("board");
  board.style.setProperty("--pic", `url("${url}")`);
  board.classList.toggle("ghost", $("puzzleGhost").checked);
  board.classList.remove("done");
  board.replaceChildren(...Array.from({ length: puz.n }, (_, i) => el("div", {
    class: "cell", "data-i": String(i),
    style: `left:${(i % k) * 100 / k}%;top:${Math.floor(i / k) * 100 / k}%;width:${100 / k}%;height:${100 / k}%` })));
  const pieces = Array.from({ length: puz.n }, (_, i) => el("div", {
    class: "piece", "data-i": String(i), tabindex: "0", role: "button", "aria-label": `Piece ${i + 1}`,
    style: `background-image:url("${url}");background-size:${k * 100}% ${k * 100}%;`
      + `background-position:${(i % k) * 100 / (k - 1)}% ${Math.floor(i / k) * 100 / (k - 1)}%` }));
  $("tray").replaceChildren(...shuffle(pieces));
  layoutPuzzle();
}

// The board as large as fits beside the tray; tray pieces scaled so they all fit beside it.
function layoutPuzzle() {
  if (!puz.p || $("puzzleGame").hidden) return;
  const wrap = document.querySelector(".puzzle-wrap"), board = $("board"), tray = $("tray");
  const ratio = (puz.p.width && puz.p.height) ? puz.p.width / puz.p.height : 4 / 3;
  const narrow = wrap.clientWidth < 760;
  const maxW = wrap.clientWidth * (narrow ? 1 : 0.6);
  const maxH = Math.max(240, innerHeight - (narrow ? 420 : 300));
  const w = Math.floor(Math.min(maxW, maxH * ratio));
  board.style.width = `${w}px`;
  board.style.height = `${Math.floor(w / ratio)}px`;
  const cw = w / puz.k, ch = w / ratio / puz.k;
  const trayW = narrow ? wrap.clientWidth : wrap.clientWidth - w - 20;
  const trayH = narrow ? 260 : w / ratio;
  const loose = Math.max(1, puz.n - puz.placed);
  const scale = Math.min(0.9, Math.sqrt((trayW * trayH) / (cw * ch * loose * 1.45)));
  tray.style.height = `${Math.floor(trayH)}px`;
  tray.style.setProperty("--pw", `${Math.floor(cw * scale)}px`);
  tray.style.setProperty("--ph", `${Math.floor(ch * scale)}px`);
  puz.cell = { w: cw, h: ch };
}

function tick() {
  $("puzzleTime").textContent = clock(Math.floor((Date.now() - puz.start) / 1000));
}

function startClock() {
  if (puz.start) return;
  puz.start = Date.now();
  puz.timer = setInterval(tick, 500);
}

function cellAt(x, y) {
  const r = $("board").getBoundingClientRect();
  if (x < r.left || x >= r.right || y < r.top || y >= r.bottom) return null;
  const c = Math.floor((x - r.left) / (r.width / puz.k)), row = Math.floor((y - r.top) / (r.height / puz.k));
  return $("board").querySelector(`.cell[data-i="${row * puz.k + c}"]`);
}

function select(piece) {
  for (const p of $("tray").querySelectorAll(".piece.sel")) p.classList.remove("sel");
  puz.sel = piece;
  if (piece) piece.classList.add("sel");
}

function shake(node) {
  node.classList.remove("shake");
  void node.offsetWidth;                              // restart the animation
  node.classList.add("shake");
}

// Drop a piece on a cell: only its own place takes it; anywhere else it goes back.
function tryPlace(piece, cell) {
  if (!cell || cell.dataset.i !== piece.dataset.i || cell.firstChild) {
    if (cell) shake(piece);
    return false;
  }
  piece.classList.remove("sel", "dragging", "shake");
  piece.removeAttribute("tabindex");
  piece.setAttribute("aria-disabled", "true");
  piece.style.removeProperty("left");
  piece.style.removeProperty("top");
  piece.style.removeProperty("width");
  piece.style.removeProperty("height");
  piece.classList.add("placed");
  cell.append(piece);
  puz.placed += 1;
  if (puz.sel === piece) puz.sel = null;
  if (puz.placed === puz.n) finishPuzzle();
  else layoutPuzzle();                                // fewer loose pieces: they can grow
  return true;
}

function setupPuzzle() {
  const tray = $("tray"), board = $("board");
  tray.addEventListener("pointerdown", (e) => {
    const piece = e.target.closest(".piece");
    if (!piece || e.button > 0) return;
    e.preventDefault();
    startClock();
    const r = piece.getBoundingClientRect();
    // (no pointer capture: the lifted piece ignores the pointer; the document follows it)
    puz.drag = { piece, x0: e.clientX, y0: e.clientY, dx: (e.clientX - r.left) / r.width, dy: (e.clientY - r.top) / r.height, moved: false };
  });
  const move = (e) => {
    const d = puz.drag;
    if (!d) return;
    if (!d.moved && Math.hypot(e.clientX - d.x0, e.clientY - d.y0) < 5) return;
    if (!d.moved) {                                   // lift it: board size, following the pointer
      d.moved = true;
      d.piece.classList.add("dragging");
      d.piece.style.width = `${puz.cell.w}px`;
      d.piece.style.height = `${puz.cell.h}px`;
    }
    d.piece.style.left = `${e.clientX - d.dx * puz.cell.w}px`;
    d.piece.style.top = `${e.clientY - d.dy * puz.cell.h}px`;
  };
  const up = (e) => {
    const d = puz.drag;
    if (!d) return;
    puz.drag = null;
    if (!d.moved) {                                   // a click: select it, then click its place
      select(puz.sel === d.piece ? null : d.piece);
      return;
    }
    // where the middle of the piece is, not the pointer
    const cx = e.clientX + (0.5 - d.dx) * puz.cell.w, cy = e.clientY + (0.5 - d.dy) * puz.cell.h;
    if (!tryPlace(d.piece, cellAt(cx, cy))) {
      d.piece.classList.remove("dragging");
      for (const k of ["left", "top", "width", "height"]) d.piece.style.removeProperty(k);
    }
  };
  document.addEventListener("pointermove", move);
  document.addEventListener("pointerup", up);
  document.addEventListener("pointercancel", up);
  board.addEventListener("click", (e) => {
    const cell = e.target.closest(".cell");
    if (puz.sel && cell) tryPlace(puz.sel, cell);
  });
  tray.addEventListener("keydown", (e) => {          // keyboard: Enter picks a piece up
    const piece = e.target.closest(".piece");
    if (piece && (e.key === "Enter" || e.key === " ")) {
      e.preventDefault();
      startClock();
      select(puz.sel === piece ? null : piece);
    }
  });
  $("puzzleSize").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-n]");
    if (!b) return;
    puz.n = Number(b.dataset.n);
    try { localStorage.setItem("puzzleSize", String(puz.n)); } catch { /* fine */ }
    buildPuzzle();
  });
  $("puzzleGhost").addEventListener("change", () => {
    board.classList.toggle("ghost", $("puzzleGhost").checked);
    try { localStorage.setItem("puzzleGhost", $("puzzleGhost").checked ? "1" : "0"); } catch { /* fine */ }
  });
  $("puzzleNew").addEventListener("click", () => startPuzzle());
  addEventListener("resize", layoutPuzzle);
}

async function finishPuzzle() {
  stopTimer();
  const secs = Math.max(1, Math.round((Date.now() - (puz.start || Date.now())) / 1000));
  $("puzzleTime").textContent = clock(secs);
  $("board").classList.add("done");
  const game = `puzzle-${puz.n}`;
  const r = await saveScore(game, secs);
  $("puzzleBest").textContent = play.best[game] ? clock(play.best[game]) : "–";
  const p = puz.p;
  $("puzzleOver").hidden = false;
  $("puzzleOver").replaceChildren(
    el("p", {}, el("b", {}, `Done in ${clock(secs)}.`), r.new ? ` Your best with ${puz.n} pieces!` : "",
      el("br"), el("span", { class: "muted" }, [p.title, p.maker, p.year].filter(Boolean).join(" · "))),
    el("span", { class: "over-actions" },
      el("button", { type: "button", class: "primary", id: "puzzleAgain", onclick: () => startPuzzle() }, "Another painting"),
      el("button", { type: "button", onclick: () => api("/api/collection", { action: "show", name: p.name })
        .then(() => toast("It's on your screens now.")).catch((e) => toast(e.message)) }, "Show it on my screens"),
      el("a", { class: "button", href: `painting.html?name=${encodeURIComponent(p.name)}` }, "Read about it")));
  $("puzzleAgain").focus();
}

// ------------------------------------------------------------------ start
async function initPlay() {
  mountShell("play");
  try {
    const n = Number(localStorage.getItem("puzzleSize"));
    if ([9, 16, 36].includes(n)) puz.n = n;
    if (localStorage.getItem("puzzleGhost") === "0") $("puzzleGhost").checked = false;
  } catch { /* fine */ }
  $("gamePick").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-game]");
    if (b) pickGame(b.dataset.game);
  });
  document.addEventListener("keydown", (e) => {
    if (play.game !== "older" || $("olderGame").hidden || e.altKey || e.ctrlKey) return;
    if (e.key === "ArrowLeft") answer(0);
    else if (e.key === "ArrowRight") answer(1);
  });
  setupPuzzle();
  const r = await api("/api/games");
  play.paintings = r.paintings || [];
  play.best = r.best || {};
  const name = new URLSearchParams(location.search).get("puzzle");
  pickGame(name || location.hash === "#puzzle" ? "puzzle" : "older", name || undefined);
}

initPlay().catch((e) => toast(`Couldn't load the games: ${e.message}`));
