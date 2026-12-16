// Teste pentru regulile de notificare și alegerea temei: `npm test` (node --test).
import { test } from "node:test";
import assert from "node:assert/strict";
import { emailAlerts, sortAlerts, weatherAlerts, WEATHER_RULES } from "../utils/alerts.js";
import { resolveTheme } from "../utils/theme.js";
import { degrees, weatherSentence } from "../utils/speech.js";

const NOW = new Date("2026-12-16T12:00:00Z");
const calm = {
 location_name: "Brașov",
 current: {
  temperature_c: 2, feels_like_c: -1, humidity_pct: 70, wind_kmh: 10,
  condition: "cloudy", description: "Înnorat",
 },
 hourly: [],
 daily: [{ time: "2026-12-16T00:00:00Z", temperature_min_c: -3, temperature_max_c: 4 }],
};
const withCurrent = (patch) => ({ ...calm, current: { ...calm.current, ...patch } });
const hour = (h, condition) => ({
 time: new Date(NOW.getTime() + h * 3600e3).toISOString(),
 temperature_c: 2,
 condition,
});

test("vreme calmă: nicio alertă", () => {
 assert.deepEqual(weatherAlerts(calm, NOW), []);
});

test("fără date sau date indisponibile: nicio alertă", () => {
 assert.deepEqual(weatherAlerts(null, NOW), []);
 assert.deepEqual(weatherAlerts(withCurrent({ condition: "unknown", wind_kmh: 99 }), NOW), []);
});

test("furtună acum: alertă urgentă", () => {
 const [a] = weatherAlerts(withCurrent({ condition: "thunderstorm" }), NOW);
 assert.equal(a.level, "urgent");
 assert.equal(a.id, "weather:storm:2026-12-16");
});

test("furtună în prognoză: avertizare doar în fereastra de ore", () => {
 const soon = { ...calm, hourly: [hour(3, "thunderstorm")] };
 const later = { ...calm, hourly: [hour(WEATHER_RULES.stormHours + 2, "thunderstorm")] };
 assert.equal(weatherAlerts(soon, NOW)[0].id, "weather:storm-soon:2026-12-16");
 assert.deepEqual(weatherAlerts(later, NOW), []);
});

test("praguri: vânt, ger, caniculă", () => {
 const ids = (w) => weatherAlerts(w, NOW).map((a) => a.id.split(":")[1]);
 assert.deepEqual(ids(withCurrent({ wind_kmh: WEATHER_RULES.windKmh })), ["wind"]);
 assert.deepEqual(ids(withCurrent({ wind_kmh: WEATHER_RULES.windKmh - 1 })), []);
 assert.deepEqual(ids(withCurrent({ temperature_c: -15 })), ["frost"]);
 assert.deepEqual(ids(withCurrent({ temperature_c: 35 })), ["heat"]);
});

test("emailuri: doar cele prioritare și necitite", () => {
 const list = {
  items: [
   { id: "a", sender_name: "Secretariat", sender_address: "s@unitbv.ro", subject: "Examen", is_priority: true, is_read: false },
   { id: "b", sender_name: "X", sender_address: "x@unitbv.ro", subject: "Citit", is_priority: true, is_read: true },
   { id: "c", sender_name: "", sender_address: "y@unitbv.ro", subject: "Normal", is_priority: false, is_read: false },
  ],
 };
 const alerts = emailAlerts(list);
 assert.equal(alerts.length, 1);
 assert.equal(alerts[0].id, "email:a");
 assert.match(alerts[0].title, /Secretariat/);
 assert.deepEqual(emailAlerts(null), []);
});

test("ordonare: urgentele înaintea avertizărilor", () => {
 const sorted = sortAlerts([
  { id: "1", level: "warning" },
  { id: "2", level: "urgent" },
  { id: "3", level: "warning" },
 ]);
 assert.deepEqual(sorted.map((a) => a.id), ["2", "1", "3"]);
});

test("tema auto: zi între 07 și 19, noapte în rest", () => {
 const at = (h) => new Date(2026, 11, 16, h, 30);
 assert.equal(resolveTheme("auto", at(6)), "dark");
 assert.equal(resolveTheme("auto", at(7)), "light");
 assert.equal(resolveTheme("auto", at(18)), "light");
 assert.equal(resolveTheme("auto", at(19)), "dark");
 assert.equal(resolveTheme("contrast", at(12)), "contrast");
 assert.equal(resolveTheme("dark", at(12)), "dark");
});

test("text vorbit: grade în cuvinte și propoziția meteo", () => {
 assert.equal(degrees(-3.4), "minus 3 grade");
 assert.equal(degrees(1), "1 grad");
 assert.equal(degrees(0), "0 grade");
 const s = weatherSentence(calm);
 assert.match(s, /Vremea în Brașov: Înnorat, 2 grade, se simte ca minus 1 grade/);
 assert.match(s, /astăzi între minus 3 grade și 4 grade/);
 assert.equal(weatherSentence(withCurrent({ condition: "unknown" })), "");
});
