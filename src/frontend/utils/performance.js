// Formatări și praguri pentru widget-ul Sistem (specificația, secțiunea 6). Funcții pure.

export const TEMP_WARN_C = 60;
export const TEMP_CRIT_C = 75;

export const SOURCE_LABELS = { email: "Email", weather: "Vreme", news: "Știri" };
export const SOURCE_ORDER = ["email", "weather", "news"];

/** normal | warning | critical | unknown */
export function tempLevel(c) {
 if (c == null || Number.isNaN(c)) return "unknown";
 if (c > TEMP_CRIT_C) return "critical";
 if (c >= TEMP_WARN_C) return "warning";
 return "normal";
}

export const clampPct = (v) => Math.max(0, Math.min(100, Number(v) || 0));

/** „1 240” — separator de mii cu spațiu, ca în specificație. */
export const groupThousands = (n) =>
 String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, " ");

export function ramUsage(usedMb, totalMb) {
 const pct = totalMb > 0 ? clampPct((usedMb / totalMb) * 100) : 0;
 const short = `${groupThousands(usedMb)} / ${groupThousands(totalMb)}`;
 return { pct, short, text: `${short} MB` };
}

/** Hit rate în procente sau null dacă nu există citiri. */
export function hitRatePct(s) {
 const total = (s?.cache_hits ?? 0) + (s?.cache_misses ?? 0);
 return total ? Math.round((s.cache_hits / total) * 100) : null;
}

export function formatLatency(ms) {
 if (ms == null) return "–";
 if (ms < 10) return `${ms.toFixed(1)} ms`;
 if (ms < 1000) return `${Math.round(ms)} ms`;
 return `${(ms / 1000).toFixed(1)} s`;
}

/** ok | failing | unknown — o sursă e „failing” după cel puțin o eroare consecutivă. */
export function sourceHealth(s) {
 if (!s) return "unknown";
 if ((s.consecutive_failures ?? 0) > 0) return "failing";
 return s.last_success_at ? "ok" : "unknown";
}

/** Sursele în ordinea fixă Email, Vreme, Știri (lipsă = rând gol). */
export function orderedSources(list) {
 const byId = Object.fromEntries((list ?? []).map((s) => [s.source, s]));
 return SOURCE_ORDER.map((id) => ({ id, label: SOURCE_LABELS[id], data: byId[id] ?? null }));
}
