import { useCallback, useEffect, useState } from "react";

const defaultIsEmpty = (data) =>
 data == null ||
 (Array.isArray(data) && data.length === 0) ||
 (Array.isArray(data.items) && data.items.length === 0);

export default function useEnvelope(
 url,
 { pollMs = 0, isEmpty = defaultIsEmpty } = {},
) {
 const [envelope, setEnvelope] = useState(null);
 const [failed, setFailed] = useState(false);
 const [fetchedAt, setFetchedAt] = useState(null);
 const [now, setNow] = useState(() => Date.now());

 const load = useCallback(
  async (signal) => {
   try {
    const res = await fetch(url, { signal });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const json = await res.json();
    setEnvelope(json);
    setFetchedAt(Date.now());
    setFailed(false);
   } catch (err) {
    if (err.name === "AbortError") return;
    setFailed(true);
   }
  },
  [url],
 );

 useEffect(() => {
  const controller = new AbortController();
  load(controller.signal);
  const id =
   pollMs > 0 ? setInterval(() => load(controller.signal), pollMs) : null;
  return () => {
   controller.abort();
   if (id) clearInterval(id);
  };
 }, [load, pollMs]);

 useEffect(() => {
  const id = setInterval(() => setNow(Date.now()), 30000);
  return () => clearInterval(id);
 }, []);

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

 return {
  data: envelope?.data ?? null,
  meta: envelope?.meta ?? null,
  status,
  ageSeconds,
  reload: () => load(),
 };
}
