import { useState, useEffect } from "react";
import useWsEvent from "./useWsEvent";

export default function useDashboardConfig() {
 const [config, setConfig] = useState(null);
 const [reloadKey, setReloadKey] = useState(0);

 useEffect(() => {
  const controller = new AbortController();

  fetch("/api/config", { signal: controller.signal })
   .then((res) => {
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.json();
   })
   .then((json) => setConfig(json))
   .catch(() => {
    /* pastram ultima configuratie */
   });

  return () => controller.abort();
 }, [reloadKey]);

 useWsEvent("config_updated", () => setReloadKey((k) => k + 1));
 useWsEvent("ws:open", () => setReloadKey((k) => k + 1));

 return config;
}
