import { useEffect, useMemo, useRef, useState } from "react";
import useEnvelope from "./useEnvelope";
import { emailAlerts, sortAlerts, weatherAlerts } from "../utils/alerts";
import { playChime } from "../utils/chime";
import { getPreference } from "../utils/preferences";

const STORE_KEY = "dashboard.dismissedAlerts";
const MAX_REMEMBERED = 200;

function loadDismissed() {
 try {
  return new Set(JSON.parse(window.localStorage.getItem(STORE_KEY) ?? "[]"));
 } catch {
  return new Set();
 }
}

function saveDismissed(set) {
 try {
  window.localStorage.setItem(STORE_KEY, JSON.stringify([...set].slice(-MAX_REMEMBERED)));
 } catch {
  /* rămâne doar în memorie */
 }
}

/** Alertele active (nedescărcate), cele urgente primele. Sunet la fiecare alertă nouă. */
export default function useAlerts() {
 const weather = useEnvelope("/api/weather", {
  widget: "weather",
  pollMs: 600000,
 });
 const email = useEnvelope("/api/email?filter=priority&limit=20", {
  widget: "email",
  pollMs: 60000,
 });
 const [dismissed, setDismissed] = useState(loadDismissed);
 const announced = useRef(new Set());

 const alerts = useMemo(
  () =>
   sortAlerts([...weatherAlerts(weather.data), ...emailAlerts(email.data)]).filter(
    (a) => !dismissed.has(a.id),
   ),
  [weather.data, email.data, dismissed],
 );

 useEffect(() => {
  const fresh = alerts.filter((a) => !announced.current.has(a.id));
  if (fresh.length === 0) return;
  fresh.forEach((a) => announced.current.add(a.id));
  if (getPreference("alertSound")) {
   playChime(fresh.some((a) => a.level === "urgent") ? "urgent" : "warning");
  }
 }, [alerts]);

 const dismiss = (id) =>
  setDismissed((prev) => {
   const next = new Set(prev);
   next.add(id);
   saveDismissed(next);
   return next;
  });

 return { alerts, dismiss };
}
