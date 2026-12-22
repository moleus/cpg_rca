// Check the standalone artifact without invoking a browser or loading a network resource.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const html = fs.readFileSync(process.argv[2], "utf8");
assert(!html.includes("@@DATA@@"));
assert(!/<script[^>]+src=/.test(html));
const elements = {};
for (const [, id] of html.matchAll(/\bid="([^"]+)"/g)) {
  assert(!(id in elements));
  elements[id] = {value: "", innerHTML: "", addEventListener(name, action) {
    assert.equal(name, "input");
    this.fire = action;
  }};
}
elements.data.textContent = html.match(/<script id="data" type="application\/json">([\s\S]*?)<\/script>/)[1];
const payload = JSON.parse(elements.data.textContent);
assert.equal(payload.graphs.length, 287);
assert.equal(payload.service.length, 1080);
assert.equal(payload.graphs.reduce((a, r) => a + r.methods, 0), 3983587);
for (const [k,v] of Object.entries({serviceMode:"full",missing:"target",cohort:"all",view:"both",
                                   cut:"variables",hard:"all",wave:"all"})) elements[k].value=v;
vm.runInNewContext(html.match(/<script>\n([\s\S]*?)<\/script>/)[1],
                   {document:{getElementById: k => elements[k]}}, {timeout:3000});
function set(key, value) {
  elements[key].value = value;
  elements[key].fire();
  for (const id of ["arc", "svc", "g", "cases", "observed", "extra"]) {
    assert(elements[id].innerHTML.length > 10);
    assert(!/NaN|undefined|Infinity/.test(elements[id].innerHTML), id);
  }
}
function contains(key, text) {
  assert(elements[key].innerHTML.replace(/\s/g, " ").includes(text), key + " should include " + text);
}
contains("svc", "25 / 30");
assert(elements.missing.disabled);
set("serviceMode","both");
assert(!elements.missing.disabled);
contains("svc", "0 / 30");
set("missing", "other");
contains("svc", "224 / 270");
set("missing","any");
contains("svc", "224 / 300");
for (const mode of ["after", "before", "5", "15", "30", "60", "120"]) set("serviceMode",mode);
contains("arc","346 / 1 482");
set("cohort","adjacent_posthoc");
contains("arc", "126 / 172");
contains("observed","105 / 217");
set("view","error_stack");
contains("observed","82 / 217");
for (const mode of ["view", "cohort", "cut"]) {
  for (const [, value] of elements[mode].innerHTML.matchAll(/value="([^"]+)"/g)) set(mode, value);
}
set("cut","variables");
set("wave","twentyfirst");
contains("g","80 / 178");
set("hard","d");
contains("g","0 / 5");
set("search","STRATOS-849");
contains("cases","STRATOS-849");
assert(!elements.cases.innerHTML.includes("STRATOS-362"));
set("search", "<img>");
assert(!elements.cases.innerHTML.includes("<img>"));
set("search","");
for (const v of ["twentieth","nineteenth","all"]) set("wave", v);
contains("extra","QPID-6898");
contains("extra","STRATOS-956");
console.log("Passed: service masks, time windows, paired ranks, path cuts, 287 snapshots and search.");
