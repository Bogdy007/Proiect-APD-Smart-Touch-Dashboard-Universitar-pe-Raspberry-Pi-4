// Teste pentru formatările widget-ului Sistem: `npm test`.
import { test } from "node:test";
import assert from "node:assert/strict";
import {
 clampPct,
 formatLatency,
 groupThousands,
 hitRatePct,
 orderedSources,
 ramUsage,
 sourceHealth,
 tempLevel,
} from "../utils/performance.js";

test("praguri de temperatură: < 60 normal, 60–75 avertisment, > 75 critic", () => {
 assert.equal(tempLevel(48.5), "normal");
 assert.equal(tempLevel(59.9), "normal");
 assert.equal(tempLevel(60), "warning");
 assert.equal(tempLevel(75), "warning");
 assert.equal(tempLevel(75.1), "critical");
 assert.equal(tempLevel(null), "unknown");
});

test("RAM: text cu separator de mii și procent", () => {
 assert.equal(groupThousands(1240), "1 240");
 assert.equal(groupThousands(820), "820");
 assert.equal(ramUsage(1240, 3790).text, "1 240 / 3 790 MB");
 assert.equal(ramUsage(1240, 3790).short, "1 240 / 3 790");
 assert.equal(Math.round(ramUsage(1895, 3790).pct), 50);
 assert.equal(ramUsage(10, 0).pct, 0);
 assert.equal(clampPct(140), 100);
 assert.equal(clampPct(-3), 0);
});

test("hit rate în procente; null fără citiri", () => {
 assert.equal(hitRatePct({ cache_hits: 3, cache_misses: 1 }), 75);
 assert.equal(hitRatePct({ cache_hits: 0, cache_misses: 0 }), null);
 assert.equal(hitRatePct(null), null);
});

test("latență: ms cu zecimală sub 10, secunde peste 1000", () => {
 assert.equal(formatLatency(null), "–");
 assert.equal(formatLatency(1.04), "1.0 ms");
 assert.equal(formatLatency(245.6), "246 ms");
 assert.equal(formatLatency(1530), "1.5 s");
});

test("starea sursei și ordinea fixă Email, Vreme, Știri", () => {
 assert.equal(sourceHealth({ consecutive_failures: 2, last_success_at: "x" }), "failing");
 assert.equal(sourceHealth({ consecutive_failures: 0, last_success_at: "x" }), "ok");
 assert.equal(sourceHealth({ consecutive_failures: 0, last_success_at: null }), "unknown");
 const rows = orderedSources([{ source: "news" }, { source: "email" }]);
 assert.deepEqual(rows.map((r) => r.label), ["Email", "Vreme", "Știri"]);
 assert.equal(rows[1].data, null);
});
