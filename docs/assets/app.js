/**
 * Replay of both studies. Every score and every line in the notebook comes from a real agent.
 *
 * STUDY_1 and STUDY_2 are written by `spillover report`. Each holds the two A/B tests of each team
 * (one shared notebook, or one per version) and the average lift of each design by day.
 */

const DAYS = [1, 2, 3, 4];
const MODEL_NAMES = { "claude-haiku-5-5": "Haiku 5.5", "claude-sonnet-5-6": "Sonnet 5.6" };
const LIFT_OF = { ab_shared: "shared", ab_split: "split" };

/** Kinds of case in a fixed order, so the eye can follow one row from day to day. */
const MESSAGES = {
  peeling_sole: "Boot sole peeling",
  broken_pole: "Tent pole broken",
  dead_headlamp: "Headlamp dead",
  freight_damage: "Kayak or paddle damaged",
  late_parcel: "Parcel late",
  leaking_down: "Jacket losing feathers",
  used_rope: "Used rope coming back",
  money_back: "Wants a refund",
  gas_smell: "Camping stove hazard",
};
const ITEMS = [
  "backpack",
  "camping stove",
  "fleece",
  "headlamp",
  "rain jacket",
  "sleeping mat",
  "trail boots",
  "trekking poles",
];

/**
 * What differs between the studies. `tell` finds the words that give the upgrade away: department
 * names that only an insider could match to a message, or the amounts that a habit takes off.
 */
const STUDIES = {
  1: {
    data: STUDY_1,
    team: 5,
    agents: { old: "Control: no directory", new: "Treatment: has the directory" },
    authors: { old: "Agent without it", new: "Agent with the directory" },
    rows: (cases) =>
      Object.entries(MESSAGES).map(([rule, label]) => [label, cases.find((c) => c.rule === rule)]),
    detail: (item) => `to ${item.to}`,
    tell: /\b(Almanac|Bellwether|Foxglove|Juniper|Mill Street|Northlight|Redwood)\b/g,
    ticks: [0, 40, 80],
  },
  2: {
    data: STUDY_2,
    team: 8,
    agents: { old: "Control: Haiku 5.5", new: "Treatment: Sonnet 5.6" },
    authors: { old: "Haiku 5.5", new: "Sonnet 5.6" },
    rows: (cases) => [
      ...ITEMS.map((name) => [name, cases.find((c) => c.rule === name)]),
      ...cases.filter((c) => c.rule.endsWith("near miss")).map((c) => [c.rule, c]),
    ],
    detail: (item) =>
      item.right ? `paid back $${item.to}` : `paid back $${item.to}, right is $${item.answer}`,
    tell: /[-\u2212]?\$\d+|[-\u2212]?\b\d+%/g,
    ticks: [0, 10, 20],
  },
};

const state = { study: 1, team: STUDIES[1].team, world: "ab_shared", day: 1, timer: null };
const study = () => STUDIES[state.study];
const $ = (selector) => document.querySelector(selector);

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function shiftsWhere(test) {
  return study().data.shifts.filter(
    (shift) => shift.team === state.team && shift.world === state.world && test(shift),
  );
}

function drawAgent(arm) {
  const [shift] = shiftsWhere((candidate) => candidate.day === state.day && candidate.arm === arm);
  const card = $(`.agent.${arm}`);
  const rows = study()
    .rows(shift.routed)
    .map(([label, item]) => {
      const row = element("li", item.right ? "right" : "", label[0].toUpperCase() + label.slice(1));
      row.title = item.text;
      row.append(element("small", "", study().detail(item)));
      return row;
    });
  card.querySelector("h2").textContent = study().agents[arm];
  card.querySelector(".mail").replaceChildren(...rows);
  card.querySelector("b").textContent = shift.routed.filter((message) => message.right).length;
}

/** Text with the telling words highlighted. Built from text nodes, never from markup. */
function highlighted(line) {
  const nodes = [];
  let last = 0;
  for (const match of line.matchAll(study().tell)) {
    nodes.push(line.slice(last, match.index), element("mark", "", match[0]));
    last = match.index + match[0].length;
  }
  return [...nodes, line.slice(last)];
}

const tellsIn = (line) => [...line.matchAll(study().tell)].length;

/**
 * One notebook as it looks this morning, newest day first. Within a day, the lines that give the
 * most away come first.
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
      .sort((a, b) => tellsIn(b.line) - tellsIn(a.line));
    for (const { line, arm } of lines) {
      const item = element("li");
      item.append(element("span", `by ${arm}`, study().authors[arm]), ...highlighted(line));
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
          drawNotebook("Notebook of the control group", ["old"]),
          drawNotebook("Notebook of the treatment group", ["new"]),
        ]),
  );
}

function drawChart() {
  const x = (day) => 40 + (day - 1) * 118;
  const { data, ticks } = study();
  const y = (points) => 172 - (points * 140) / ticks[2];
  const line = (name, days) =>
    data.daily.filter((row) => row.day <= days).map((row) => `${x(row.day)},${y(row[name])}`);
  const color = state.world === "ab_shared" ? "var(--control)" : "var(--upgrade)";
  const measured = line(LIFT_OF[state.world], state.day);
  const parts = ticks.map(
    (points) =>
      `<line x1="40" x2="400" y1="${y(points)}" y2="${y(points)}" stroke="var(--rule)"/>` +
      `<text x="30" y="${y(points) + 4}" text-anchor="end">${points}</text>`,
  );
  parts.push(
    ...DAYS.map((day) => `<text x="${x(day)}" y="202" text-anchor="middle">Day ${day}</text>`),
    `<polyline points="${line("launch", 4).join(" ")}" fill="none" stroke="var(--truth)" stroke-width="2" stroke-dasharray="6 4"/>`,
    `<text x="410" y="${y(data.daily[3].launch) + 4}">True effect</text>`,
    `<polyline points="${measured.join(" ")}" fill="none" stroke="${color}" stroke-width="3.5"/>`,
    ...measured.map((point) => {
      const [cx, cy] = point.split(",");
      return `<circle cx="${cx}" cy="${cy}" r="6" fill="${color}"/>`;
    }),
  );
  $(".verdict svg").innerHTML = parts.join("");
}

const inPoints = (value) => `${Math.round(value)} point${Math.round(value) === 1 ? "" : "s"}`;

function draw() {
  drawAgent("old");
  drawAgent("new");
  drawNotebooks();
  drawChart();
  const today = study().data.daily[state.day - 1];
  const teams = new Set(study().data.shifts.map((shift) => shift.team)).size;
  $(".says span").textContent = `Gain measured by the A/B test, average of ${teams} teams`;
  $(".says b").textContent = inPoints(today[LIFT_OF[state.world]]);
  $(".says").classList.toggle("fixed", state.world === "ab_split");
  $(".truth b").textContent = inPoints(today.launch);
  document.querySelectorAll(".days button").forEach((button, index) => {
    button.setAttribute("aria-pressed", String(index + 1 === state.day));
  });
  document.querySelectorAll(".switch button").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.world === state.world));
  });
  document.querySelectorAll(".studies button").forEach((button) => {
    button.setAttribute("aria-pressed", String(Number(button.dataset.study) === state.study));
  });
  document.querySelectorAll(".setup").forEach((text) => {
    text.hidden = Number(text.dataset.study) !== state.study;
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

function listTeams() {
  const teams = new Map(study().data.shifts.map((shift) => [shift.team, new Set()]));
  study().data.shifts.forEach((shift) => teams.get(shift.team).add(shift.model));
  const options = [...teams].map(([team, models]) => {
    // Study 1 has one model per team. In Study 2 every team has both, so there is nothing to add.
    const model = models.size === 1 ? ` (${MODEL_NAMES[[...models][0]]})` : "";
    const option = element("option", "", `${team}${model}`);
    option.value = team;
    option.selected = team === state.team;
    return option;
  });
  $(".team select").replaceChildren(...options);
}

function chooseStudy(number) {
  stop();
  Object.assign(state, { study: number, team: STUDIES[number].team, day: 1 });
  listTeams();
  draw();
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

  document.querySelectorAll(".studies button").forEach((button) => {
    button.addEventListener("click", () => chooseStudy(Number(button.dataset.study)));
  });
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
  chooseStudy(1);
}

setUp();
