const entries = new Map();
const listeners = new Set();
let oldest = null;

function recompute() {
 let next = null;
 entries.forEach((time) => {
  if (next == null || time < next) next = time;
 });
 if (next !== oldest) {
  oldest = next;
  listeners.forEach((listener) => listener());
 }
}

export function reportStale(id, dataTime) {
 if (dataTime == null) entries.delete(id);
 else entries.set(id, dataTime);
 recompute();
}

export function subscribeStale(listener) {
 listeners.add(listener);
 return () => listeners.delete(listener);
}

export function getOldestStale() {
 return oldest;
}
