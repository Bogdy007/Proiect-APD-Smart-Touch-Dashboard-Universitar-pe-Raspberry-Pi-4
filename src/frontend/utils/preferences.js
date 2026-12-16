// Preferințe de afișare păstrate pe dispozitiv (kiosk-ul are un singur ecran).
// localStorage poate lipsi sau arunca excepții (mod privat, cotă plină):
// atunci valorile rămân doar în memorie până la reîncărcare.
import { useSyncExternalStore } from "react";

const PREFIX = "dashboard.";

export const DEFAULT_PREFERENCES = {
 theme: "auto", // auto | light | dark | contrast
 alertSound: true,
};

const memory = { ...DEFAULT_PREFERENCES };
const listeners = new Set();

function read(key) {
 try {
  const raw = window.localStorage.getItem(PREFIX + key);
  if (raw != null) return JSON.parse(raw);
 } catch {
  /* fără localStorage: folosim memoria */
 }
 return memory[key];
}

export function getPreference(key) {
 return read(key) ?? DEFAULT_PREFERENCES[key];
}

export function setPreference(key, value) {
 memory[key] = value;
 try {
  window.localStorage.setItem(PREFIX + key, JSON.stringify(value));
 } catch {
  /* rămâne doar în memorie */
 }
 listeners.forEach((fn) => fn());
}

function subscribe(fn) {
 listeners.add(fn);
 return () => listeners.delete(fn);
}

export function usePreference(key) {
 const value = useSyncExternalStore(subscribe, () => getPreference(key));
 return [value, (next) => setPreference(key, next)];
}
