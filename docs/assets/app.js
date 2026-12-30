/**
 * Replay of the pilot. Every score and every line in the notebook comes from a real agent.
 *
 * REPLAY is written by `spillover report`. It holds the two A/B tests of each team (one shared
 * notebook, or one per version) and the average lift of each design by day.
 */

const DAYS = [1, 2, 3, 4];
const MODEL_NAMES = { "claude-haiku-5-5": "Haiku 5.5", "claude-sonnet-5-6": "Sonnet 5.6" };
const LIFT_OF = { ab_shared: "shared", ab_split: "split" };

/** Message types in a fixed order, so the eye can follow one row from day to day. */
const TYPES = {
  peeling_sole: "Boot sole peeling",
  broken_pole: "Tent pole broken",
  dead_headlamp: "Headlamp dead",
  freight_damage: "Kayak or paddle damaged",
  late_parcel: "Parcel late",
  leaking_down: "Jacket losing feathers",
  used_rope: "Used rope coming back",
  money_back: "Wants a refund",
  gas_smell: "Stove smells of gas",
};
/** Teams that only an insider could match to a message. */
const INSIDER_TEAMS = /\b(Almanac|Bellwether|Foxglove|Juniper|Mill Street|Northlight|Redwood)\b/g;

const state = { team: 5, world: "ab_shared", day: 1, timer: null };
const $ = (selector) => document.querySelector(selector);

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function shiftsWhere(test) {
  return REPLAY.shifts.filter(
    (shift) => shift.team === state.team && shift.world === state.world && test(shift),
  );
}

function drawAgent(arm) {
  const [shift] = shiftsWhere((candidate) => candidate.day === state.day && candidate.arm === arm);
  const card = $(`.agent.${arm}`);
  const routed = Object.fromEntries(shift.routed.map((message) => [message.rule, message]));
  const rows = Object.entries(TYPES).map(([rule, label]) => {
    const row = element("li", routed[rule].right ? "right" : "", label);
    row.title = routed[rule].text;
    row.append(element("small", "", `to ${routed[rule].to}`));
    return row;
  });
  card.querySelector(".mail").replaceChildren(...rows);
  card.querySelector("b").textContent = shift.routed.filter((message) => message.right).length;
}

/** Text with the insider team names highlighted. Built from text nodes, never from markup. */
function highlighted(line) {
  const nodes = [];
  let last = 0;
  for (const match of line.matchAll(INSIDER_TEAMS)) {
    nodes.push(line.slice(last, match.index), element("mark", "", match[0]));
    last = match.index + match[0].length;
  }
  return [...nodes, line.slice(last)];
}

const insiderTeamsIn = (line) => [...line.matchAll(INSIDER_TEAMS)].length;

/**
 * One notebook as it looks this morning, newest day first. Within a day, lines that name the most
 * insider teams come first, because those are the lines that give the upgrade away.
 */
function drawNotebook(title, arms) {
  const book = element("section", "notebook");
  book.append(element("h3", "", title));
  const earlier = shiftsWhere((shift) => shift.day < state.day && arms.includes(shift.arm));
  if (!earlier.some((shift) => shift.notes.length)) {
    const list = element("ul");
    list.append(element("li", "empty", "Nothing written yet."));
    book.append(list);
  }
  for (const day of DAYS.filter((candidate) => candidate < state.day).reverse()) {
    const list = element("ul");
    const lines = earlier
      .filter((shift) => shift.day === day)
      .flatMap((shift) => shift.notes.map((line) => ({ line, arm: shift.arm })))
      .sort((a, b) => insiderTeamsIn(b.line) - insiderTeamsIn(a.line));
    for (const { line, arm } of lines) {
      const item = element("li");
      const author = arm === "new" ? "Agent with the directory" : "Agent without it";
      item.append(element("span", `by ${arm}`, author), ...highlighted(line));
      if (day < state.day - 1) item.style.animation = "none";
      list.append(item);
    }
    if (list.childElementCount) book.append(element("h3", "", `Written on day ${day}`), list);
  }
  return book;
}

function drawNotebooks() {
  const shared = state.world === "ab_shared";
  const box = $(".notebooks");
  box.classList.toggle("two", !shared);
  box.replaceChildren(
    ...(shared
      ? [drawNotebook(`The notebook on the morning of day ${state.day}`, ["old", "new"])]
      : [
          drawNotebook("Notebook of the agents without the directory", ["old"]),
          drawNotebook("Notebook of the agents with it", ["new"]),
        ]),
  );
}

function drawChart() {
  const x = (day) => 40 + (day - 1) * 118;
  const y = (points) => 172 - points * 1.75;
  const line = (name, days) =>
    REPLAY.daily.filter((row) => row.day <= days).map((row) => `${x(row.day)},${y(row[name])}`);
  const color = state.world === "ab_shared" ? "var(--control)" : "var(--upgrade)";
  const measured = line(LIFT_OF[state.world], state.day);
  const parts = [0, 40, 80].map(
    (points) =>
      `<line x1="40" x2="400" y1="${y(points)}" y2="${y(points)}" stroke="var(--rule)"/>` +
      `<text x="30" y="${y(points) + 4}" text-anchor="end">${points}</text>`,
  );
  parts.push(
    ...DAYS.map((day) => `<text x="${x(day)}" y="202" text-anchor="middle">Day ${day}</text>`),
    `<polyline points="${line("launch", 4).join(" ")}" fill="none" stroke="var(--truth)" stroke-width="2" stroke-dasharray="6 4"/>`,
    `<text x="410" y="${y(REPLAY.daily[3].launch) + 4}">Effect of a launch</text>`,
    `<polyline points="${measured.join(" ")}" fill="none" stroke="${color}" stroke-width="3.5"/>`,
    ...measured.map((point) => {
      const [cx, cy] = point.split(",");
      return `<circle cx="${cx}" cy="${cy}" r="6" fill="${color}"/>`;
    }),
  );
  $(".verdict svg").innerHTML = parts.join("");
}

function draw() {
  drawAgent("old");
  drawAgent("new");
  drawNotebooks();
  drawChart();
  const today = REPLAY.daily[state.day - 1];
  $(".says b").textContent = `${Math.round(today[LIFT_OF[state.world]])} points`;
  $(".says").classList.toggle("fixed", state.world === "ab_split");
  $(".truth b").textContent = `${Math.round(today.launch)} points`;
  document.querySelectorAll(".days button").forEach((button, index) => {
    button.setAttribute("aria-pressed", String(index + 1 === state.day));
  });
  document.querySelectorAll(".switch button").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.world === state.world));
  });
  $(".play").textContent = state.timer ? "Pause" : "Play the week";
}

function stop() {
  clearInterval(state.timer);
  state.timer = null;
}

function play() {
  if (state.day === DAYS.length) state.day = 1;
  state.timer = setInterval(() => {
    state.day += 1;
    if (state.day === DAYS.length) stop();
    draw();
  }, 2600);
}

function setUp() {
  const buttons = DAYS.map((day) => {
    const button = element("button", "", `Day ${day}`);
    button.type = "button";
    button.addEventListener("click", () => {
      stop();
      state.day = day;
      draw();
    });
    return button;
  });
  $(".days").append(...buttons);

  const teams = new Map(REPLAY.shifts.map((shift) => [shift.team, shift.model]));
  for (const [team, model] of teams) {
    const option = element("option", "", `${team} (${MODEL_NAMES[model] ?? model})`);
    option.value = team;
    option.selected = team === state.team;
    $(".team select").append(option);
  }
  $(".team select").addEventListener("change", (event) => {
    state.team = Number(event.target.value);
    draw();
  });
  document.querySelectorAll(".switch button").forEach((button) => {
    button.addEventListener("click", () => {
      state.world = button.dataset.world;
      draw();
    });
  });
  $(".play").addEventListener("click", () => {
    if (state.timer) stop();
    else play();
    draw();
  });
  draw();
}

setUp();
