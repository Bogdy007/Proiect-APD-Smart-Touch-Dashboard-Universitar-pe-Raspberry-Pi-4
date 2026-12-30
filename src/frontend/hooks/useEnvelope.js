import { useEffect, useId, useState } from "react";
import useWsEvent from "./useWsEvent";
import { reportStale } from "../utils/offlineStore";

const defaultIsEmpty = (data) =>
 data == null ||
 (Array.isArray(data) && data.length === 0) ||
 (Array.isArray(data.items) && data.items.length === 0);

export default function useEnvelope(
 url,
 { widget, pollMs = 0, isEmpty = defaultIsEmpty } = {},
) {
 const [envelope, setEnvelope] = useState(null);
 const [failed, setFailed] = useState(false);
 const [fetchedAt, setFetchedAt] = useState(null);
 const [now, setNow] = useState(() => Date.now());

 const [reloadKey, setReloadKey] = useState(0);
 const reload = () => setReloadKey((k) => k + 1);

 useWsEvent("data_updated", (payload) => {
  if (widget && payload?.widget === widget) reload();
 });
 useWsEvent("ws:open", reload);
 useWsEvent("connectivity_changed", reload);

 useEffect(() => {
  const controller = new AbortController();

  fetch(url, { signal: controller.signal })
   .then((res) => {
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.json();
   })
   .then((json) => {
    setEnvelope(json);
    setFetchedAt(Date.now());
    setFailed(false);
   })
   .catch((err) => {
    if (err.name === "AbortError") return;
    setFailed(true);
   });

  return () => controller.abort();
 }, [url, reloadKey]);

 useEffect(() => {
  const id = setInterval(() => setNow(Date.now()), 30000);
  return () => clearInterval(id);
 }, []);

 useEffect(() => {
  if (!pollMs || pollMs <= 0) return;
  const id = setInterval(() => setReloadKey((k) => k + 1), pollMs);
  return () => clearInterval(id);
 }, [pollMs]);

 let status;
 if (envelope == null) {
  status = failed ? "no-data" : "loading";
 } else {
  const empty = isEmpty(envelope.data, envelope.meta);
  const stale = envelope.meta?.is_stale === true || failed;
  if (empty) status = stale ? "no-data" : "empty";
  else status = stale ? "stale" : "live";
 }

 const baseAge = envelope?.meta?.age_seconds;
 const ageSeconds =
  baseAge == null || fetchedAt == null
   ? null
   : baseAge + (now - fetchedAt) / 1000;

 const id = useId();
 const dataTime =
  baseAge == null || fetchedAt == null ? null : fetchedAt - baseAge * 1000;
 const staleTime = status === "stale" ? dataTime : null;

 useEffect(() => {
  reportStale(id, staleTime);
  return () => reportStale(id, null);
 }, [id, staleTime]);

 return {
  data: envelope?.data ?? null,
  meta: envelope?.meta ?? null,
  status,
  ageSeconds,
  reload,
 };
}
