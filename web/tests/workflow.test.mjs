// What keeps the Pages workflow from publishing anything but a release.
import assert from "node:assert/strict";
import fs from "node:fs";
import { test } from "node:test";

const ROOT = new URL("../../", import.meta.url);
const read = (path) => fs.readFileSync(new URL(path, ROOT));
const WORKFLOW = read(".github/workflows/web-player.yml").toString();
const CALLER = read(".github/workflows/pages.yml").toString();
const GUARD = "    if: github.repository == inputs.repository && !github.event.repository.private";
const jobsOf = (text) => text.slice(text.indexOf("\njobs:\n") + 7).split(/^(?=  [\w-]+:$)/m).filter(Boolean);

test("every job runs only in the repository named, while it is public", () => {
  const jobs = jobsOf(WORKFLOW);
  assert.equal(jobs.length, 2);
  for (const job of jobs) assert.equal(job.split("\n")[1], GUARD, job.split("\n")[0]);
  assert.match(WORKFLOW, /repository:\n +description: .*\n +type: string\n +required: true\n/);
});

test("the engine publishes only from the repository of its releases", () => {
  const jobs = jobsOf(CALLER);
  assert.equal(jobs.length, 1);
  assert.match(jobs[0], /^    uses: \.\/\.github\/workflows\/web-player\.yml$/m);
  assert.match(jobs[0], /^      repository: yuuki3655\/TwinoteRhythm$/m);
});

test("every action is pinned to a commit", () => {
  const uses = WORKFLOW.match(/uses: .*/g);
  assert.ok(uses.length >= 4);
  for (const u of uses) assert.match(u, /@[0-9a-f]{40} # v[\d.]+$/);
});

test("the site has the core ROM and nothing unexpected", () => {
  assert.deepEqual(fs.readdirSync(new URL("build/web", ROOT)).sort(), [
    "LICENSE.txt", "binjgb-LICENSE.txt", "binjgb.wasm", "emulator-worklet.js",
    "index.html", "player.js", "style.css", "twinote_rhythm.gbc",
  ]);
  assert.ok(read("build/web/twinote_rhythm.gbc").equals(read("build/twinote_rhythm.gbc")));
});

test("the download is the ROM the page plays", () => {
  const page = read("build/web/index.html").toString();
  const rom = page.match(/data-rom="([^"]+)"/)[1];
  assert.equal(page.match(/<a id="download" href="([^"]+)" download>/)[1], rom);
  assert.equal(read("build/web/" + rom).length, 1024 * 1024);
  assert.match(page, /\(1 MB\)/);
  assert.doesNotMatch(page, /\{\{/);
});
