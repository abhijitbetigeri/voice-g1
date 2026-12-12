#!/usr/bin/env bash
# Runs inside a cloud job (see cloud/job.sh), on a Node image: checks the page's script
# without a browser. It does NOT render the page: nothing here says what it looks like.
#
#   IMAGE=node:22 cloud/job.sh cloud/page_check.sh web/index.html
#   # and, to compare the offline keyword matcher with an older page as well:
#   SRC=<dir holding web/index.html and base/web/index.html> IMAGE=node:22 cloud/job.sh cloud/page_check.sh web/index.html base/web/index.html
#
# 1. The module script of web/index.html parses (node --check).
# 2. The `walk` page tool forwards on_ice, speed and direction, and a call without a
#    direction sends the message the page always sent.
# 3. The offline keyword matcher: what each typed sentence calls. With base/web/index.html
#    present, the sentences the older page understood must call the same thing in both.
# 4. The status card: what the badge says for each mode and direction.
#
# Parts 2 to 4 run the page's own source text for those functions (cut out between fixed
# markers) against stand-ins for the socket and the document. Exit status 0 only if all pass.
set -uo pipefail
node --version
cat > /tmp/page_check.mjs <<'JS'
import fs from "node:fs";
import vm from "node:vm";
import { execFileSync } from "node:child_process";

let failed = 0;
const check = (ok, what) => { console.log((ok ? "PASS " : "FAIL ") + what); if (!ok) failed++; };

function load(path) {
  const html = fs.readFileSync(path, "utf8");
  const start = html.indexOf('<script type="module">'), end = html.indexOf("</script>", start);
  const script = html.slice(start + '<script type="module">'.length, end);
  const cut = (from, to) => { const i = script.indexOf(from), j = script.indexOf(to, i); if (i < 0 || j < 0) throw new Error(`marker not found in ${path}: ${from.slice(0, 40)}`); return script.slice(i, j); };
  const parts = cut("const NOTABLE = ", "/* ------------------------------------------------------------ robot tools")
    + cut("async function run(action, robot, args) {", "/* Bravo's radio voice")
    + cut("async function text(t) {", '$("say").addEventListener');
  const sent = [], said = [], els = {};
  const ctx = vm.createContext({
    sent, said, els, console, JSON, Math,
    $: (id) => (els[id] ||= { textContent: "", className: "" }),
    NAMES: ["alpha", "bravo"], tags: [{ textContent: "" }, { textContent: "" }],
    say: (kind, who, t) => said.push([kind, who, t]), radio: () => {}, conversation: null,
    cmd: async (action, robot, args = {}) => { sent.push(JSON.parse(JSON.stringify({ action, robot, args }))); return { ok: true, message: "done" }; },
  });
  vm.runInContext("var lastStatus = null;\n" + parts + "\nglobalThis.api = { onStatus, tools, text, NOTABLE };", ctx);
  return { script, html, sent, said, els, api: ctx.api, tags: ctx.tags };
}

const page = load("web/index.html");

// 1. the whole module script parses
fs.writeFileSync("/tmp/page_script.mjs", page.script);
try { execFileSync(process.execPath, ["--check", "/tmp/page_script.mjs"], { stdio: "pipe" }); check(true, `1. the module script of web/index.html parses (${page.script.split("\n").length} lines)`); }
catch (e) { check(false, "1. the module script of web/index.html parses: " + String(e.stderr || e).slice(0, 600)); }

// 2. the walk tool
const last = (p) => p.sent[p.sent.length - 1];
await page.api.tools.walk({ robot: "alpha", on_ice: true, speed: 0.6 });
check(JSON.stringify(last(page)) === JSON.stringify({ action: "walk", robot: "alpha", args: { on_ice: true, speed: 0.6 } }), "2. walk without a direction sends what the page always sent: " + JSON.stringify(last(page)));
await page.api.tools.walk({});
check(JSON.stringify(last(page)) === JSON.stringify({ action: "walk", robot: "alpha", args: { on_ice: false } }), "2. walk with nothing said: " + JSON.stringify(last(page)));
await page.api.tools.walk({ robot: "bravo", direction: "backward", speed: 0.3 });
check(JSON.stringify(last(page)) === JSON.stringify({ action: "walk", robot: "bravo", args: { on_ice: false, speed: 0.3, direction: "backward" } }), "2. walk backward forwards the direction: " + JSON.stringify(last(page)));
await page.api.tools.walk({ robot: "alpha", direction: 5 });
check(last(page).args.direction === 5, "2. a direction is forwarded as the model wrote it, not repaired (the server refuses it): " + JSON.stringify(last(page)));

// 3. the offline keyword matcher
async function typed(p, sentence) {
  const n = p.sent.length;
  await p.api.text(sentence);
  const calls = p.sent.slice(n);
  if (calls.length > 1) return "MORE THAN ONE CALL " + JSON.stringify(calls);
  return calls.length ? JSON.stringify(calls[0]) : "no tool (the offline help line)";
}
const want = [
  ["Alpha, turn around and go back.", { action: "walk", robot: "alpha", args: { on_ice: false, direction: "back" } }],   // the new chip
  ["go back", { action: "walk", robot: "alpha", args: { on_ice: false, direction: "back" } }],
  ["Bravo, come back.", { action: "walk", robot: "bravo", args: { on_ice: false, direction: "back" } }],
  ["turn around", { action: "walk", robot: "alpha", args: { on_ice: false, direction: "back" } }],
  ["walk back to the start", { action: "walk", robot: "alpha", args: { on_ice: false, direction: "back" } }],
  ["go back onto the ice", { action: "walk", robot: "alpha", args: { on_ice: true, direction: "back" } }],
  ["walk backwards", { action: "walk", robot: "alpha", args: { on_ice: false, direction: "backward" } }],
  ["Alpha, walk backward on the ice", { action: "walk", robot: "alpha", args: { on_ice: true, direction: "backward" } }],
  ["Back up a bit, Bravo.", { action: "walk", robot: "bravo", args: { on_ice: false, direction: "backward" } }],
  ["step back", { action: "walk", robot: "alpha", args: { on_ice: false, direction: "backward" } }],
  ["reverse", { action: "walk", robot: "alpha", args: { on_ice: false, direction: "backward" } }],
  ["stop going back", { action: "stop", robot: "alpha", args: {} }],
  ["get back up", { action: "get_up", robot: "alpha", args: { then_walk: false } }],
];
for (const [sentence, call] of want) {
  const got = await typed(page, sentence);
  check(got === JSON.stringify(call), `3. typed "${sentence}" -> ${got}`);
}
const old = ["Alpha, walk on the ice.", "Alpha, fall down.", "Alpha, get up and walk again.", "Alpha, call Bravo and walk together.", "Pick up the beam together and carry it to the far rack.", "Reset the scene.",
  "walk", "Bravo, walk on the ice", "go forward", "stop", "Bravo, stop.", "get up", "fall down", "where are the robots?", "Bravo, call Alpha", "hello there"];
if (fs.existsSync("base/web/index.html")) {
  const base = load("base/web/index.html");
  for (const sentence of old) {
    const a = await typed(base, sentence), b = await typed(page, sentence);
    check(a === b, `3. typed "${sentence}" calls the same thing as on the older page: ${b}` + (a === b ? "" : ` (older page: ${a})`));
  }
} else {
  for (const sentence of old) console.log(`INFO 3. typed "${sentence}" -> ${await typed(page, sentence)} (no older page was sent to compare with)`);
}

// 4. the status card
const robot = (mode, extra = {}) => ({ mode, x: 1, y: 0, yaw_deg: 0, on_ice: false, upright: true, ...extra });
const badge = (r) => { page.api.onStatus({ type: "status", robots: { alpha: r, bravo: robot("idle", { direction: "", turning: false }) }, events: [] }); return page.els["alpha-mode"].textContent + " | " + page.els["alpha-mode"].className + " | " + page.tags[0].textContent; };
const cards = [
  [robot("walking"), "walking | badge walking | ALPHA · walking"],                                      // an older server: no direction at all
  [robot("walking", { direction: "forward", turning: false }), "walking | badge walking | ALPHA · walking"],
  [robot("walking", { direction: "backward", turning: false }), "walking backward | badge walking | ALPHA · walking backward"],
  [robot("walking", { direction: "back", turning: true }), "turning around | badge walking | ALPHA · turning around"],
  [robot("walking", { direction: "back", turning: false }), "walking back | badge walking | ALPHA · walking back"],
  [robot("getting_up", { direction: "", turning: false }), "getting up | badge getting_up | ALPHA · getting up"],
  [robot("idle", { direction: "", turning: false }), "idle | badge idle | ALPHA · idle"],
];
for (const [r, text] of cards) { const got = badge(r); check(got === text, `4. status ${r.mode}${r.direction ? " " + r.direction : ""}${r.turning ? " (turning)" : ""}: the card says "${got}"`); }
for (const [event, shown] of [["Alpha turned around and is walking back at 0.5 m/s.", true], ["Alpha stopped: Bravo is in its way.", true], ["Alpha backed up 3 m and stopped.", true],
  ["Bravo stopped following: Alpha is going back.", true], ["Alpha turned to the ice and is walking back onto it at 0.5 m/s.", true], ["Alpha reached the cargo rack and stopped.", true],
  ["Alpha walking backward at 0.3 m/s.", false], ["Alpha is turning around to walk back at 0.5 m/s.", false], ["Alpha walking at 0.5 m/s.", false], ["Alpha stopped.", false]])
  check(page.api.NOTABLE.test(event) === shown, `4. the event "${event}" is ${shown ? "shown in the transcript and passed to the agent" : "not repeated (the tool's reply already said it)"}`);

console.log(`\nRESULT page check: ${failed} failed`);
process.exit(failed ? 1 : 0);
JS
node /tmp/page_check.mjs
rc=$?
echo "=== done, exit $rc"
exit $rc
