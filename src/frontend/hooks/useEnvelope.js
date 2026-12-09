import {useEffect, useState } from "react";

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

 const [reloadKey, setReloadKey] = useState(0);

 useEffect(() => {
  const controller = new AbortController();

  function run() {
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
  }

  run();
  const id = pollMs > 0 ? setInterval(run, pollMs) : null;
  return () => {
   controller.abort();
   if (id) clearInterval(id);
  };
 }, [url, pollMs, reloadKey]);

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
  reload: () => setReloadKey((k) => k + 1),
 };
}
