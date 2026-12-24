// The What's on module without a screen: rows from any app, focus kept over a refresh, Not interested,
// search over everything this TV knows, and titles kept in My List that the app has published again.
var fs = require("fs"), vm = require("vm"), assert = require("assert");
var W = __dirname + "/../tv-home/web/";

function el() {
  return { innerHTML: "", className: "", style: { setProperty: function () {} }, children: [], insertAdjacentHTML: function () {},
    classList: { toggle: function () {}, add: function () {}, remove: function () {} }, querySelectorAll: function () { return []; } };
}
function home(opts) {
  var H = { zone: "grid", pub: opts.pub, toasts: [], kept: opts.kept || {}, opened: [], launched: [], live: null };
  var els = { "reco-ov": el(), "reco-hero": el() }, root = el();
  var ctx = { console: console, Promise: Promise, setInterval: function () {}, setTimeout: setTimeout, clearTimeout: clearTimeout, encodeURIComponent: encodeURIComponent,
    fetch: function (u) { throw new Error("no request expected: " + u); },
    document: { getElementById: function (id) { return els[id] || null; }, querySelector: function () { return null; }, documentElement: root } };
  ctx.window = ctx;
  ctx.TVOS = { published: function () { return JSON.stringify({ items: H.pub }); },
    openPublished: function (id) { var ok = H.pub.some(function (x) { return x.id === id; }); if (ok) H.opened.push(id); return ok; } };
  vm.createContext(ctx);
  ["logic.js", "sources.js", "reco.js"].forEach(function (f) { vm.runInContext(fs.readFileSync(W + f, "utf8"), ctx); });
  var R = H.R = ctx.Reco;
  R.init({ t: function (k, v) { return k + (v && v.title ? ":" + v.title : ""); }, esc: String, TV: ctx.TVOS, icon: function () { return ""; }, st: function () { return {}; },
    keep: function (k, v) { H.kept[k] = JSON.parse(JSON.stringify(v)); }, kept: function (k) { return H.kept[k] || null; }, is24: function () { return true; }, locale: function () { return "en-NZ"; },
    packages: function () { return opts.apps.map(function (a) { return a.pkg; }); }, apps: function () { return opts.apps; }, shows: function () { return opts.shows || []; },
    zone: function () { return H.zone; }, setZone: function (z) { H.zone = z; }, repaint: function () {}, iconUrl: function () { return ""; },
    launch: function (p) { H.launched.push(p); return true; }, toast: function (s) { H.toasts.push(s); } });
  return H;
}
function pub(id, pkg, title) { return { id: id, "package": pkg, title: title }; }
var F = "org.example.films", N = "com.netflix.ninja", STORE = "com.android.vending";
var apps = [{ pkg: N, name: "Netflix" }, { pkg: F, name: "Films" }, { pkg: STORE, name: "Play Store" }];
var all = [pub("pp:1", N, "Alpha"), pub("pp:2", N, "Beta"), pub("pp:3", F, "Caf\u00e9 Nights"), pub("pp:4", F, "Delta"), pub("pp:5", F, "Echo"), pub("pp:6", STORE, "Buy this game"), pub("pp:7", "org.not.installed", "Ghost")];
var names = function (H) { return JSON.parse(JSON.stringify(H.R.state().rows.map(function (r) { return r.id + ":" + r.n; }))); };
var type = function (H, s) { s.split("").forEach(function (c) { H.R.key({ key: c }); }); return JSON.parse(JSON.stringify(H.R.state().results)); };

var H = home({ apps: apps, pub: all, shows: [{ id: "9", title: "Gamma", app: { "package": "org.other.app" } }] });
H.R.refresh().then(function () {
  assert.deepStrictEqual(names(H), ["netflix:2", F + ":3"], "a row for every app that publishes, none for the store");

  // the focus stays on its title when the app publishes afresh, and never points past the end of a row
  H.zone = "xrow"; H.R.xr = 1; H.R.xi = 2;
  assert.strictEqual(H.R.current().title, "Echo");
  H.pub = [all[4], all[2], all[0]];
  return H.R.refresh();
}).then(function () {
  assert.strictEqual(H.R.current().title, "Echo");
  H.R.xi = 1; H.pub = [all[4], all[0]];
  return H.R.refresh();
}).then(function () {
  assert.strictEqual(H.R.current().title, "Echo", "the last title left in the row");
  H.pub = [];
  return H.R.refresh();
}).then(function () {
  assert.strictEqual(H.zone, "grid", "no rows left: back to the apps");
  assert.strictEqual(H.R.rowMove(1, 0), ""); assert.strictEqual(H.R.current(), null);
  H.pub = all.slice();
  return H.R.refresh();
}).then(function () {
  // Not interested, kept on the TV
  H.R.hide({ title: "Delta", platform: F, pkg: F });
  assert.deepStrictEqual(names(H), ["netflix:2", F + ":2"]);
  assert.strictEqual(H.kept["tvhome.hidden"].length, 1);
  assert.strictEqual(H.R.hiddenCount(), 1);

  // search: apps by name, Continue watching, what the apps publish; never the store's promotions or hidden titles
  H.R.openSearch();
  assert.deepStrictEqual(type(H, "films"), ["Films"]);
  H.R.back(); H.R.openSearch();
  assert.deepStrictEqual(type(H, "cafe"), ["Caf\u00e9 Nights"]);
  H.R.back(); H.R.openSearch();
  assert.deepStrictEqual(type(H, "gamma"), ["Gamma"]);
  H.R.back(); H.R.openSearch();
  assert.deepStrictEqual(type(H, "buy"), []);
  H.R.back(); H.R.openSearch();
  assert.deepStrictEqual(type(H, "delta"), []);
  H.R.back();

  // a title kept in My List opens after the app has published its titles afresh, under a new id
  var it = { title: "Alpha", platform: "netflix", pkg: N, pid: "pp:1", source: "published" };
  H.R.toggleList(it);
  H.pub = [pub("pp:91", N, "Alpha")];
  H.R.open(H.R.listItems()[0]);
  assert.deepStrictEqual(H.opened, ["pp:91"]);
  H.pub = [];
  H.R.open(H.R.listItems()[0]);
  assert.deepStrictEqual(H.launched, [N]);
  assert.ok(/opening_search:Alpha/.test(H.toasts[H.toasts.length - 1]), "it says to look for the title there");
  H.pub = all.slice();
  return H.R.unhideAll();
}).then(function () {
  return new Promise(function (r) { setTimeout(r, 10); });
}).then(function () {
  assert.deepStrictEqual(names(H), ["netflix:2", F + ":3"]);
  // damaged storage is not a crash
  var D = home({ apps: apps, pub: all, kept: { "tvhome.mylist": [null, { title: "Kept" }, 5], "tvhome.hidden": { a: 1 } } });
  assert.strictEqual(D.R.listItems().length, 1); assert.strictEqual(D.R.hiddenCount(), 0);
  console.log("What's on tests passed.");
}).catch(function (e) { console.error(e); process.exit(1); });
