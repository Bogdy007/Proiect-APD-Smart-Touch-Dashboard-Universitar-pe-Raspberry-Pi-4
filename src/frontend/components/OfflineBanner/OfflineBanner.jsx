import { useEffect, useState, useSyncExternalStore } from "react";
import { getOldestStale, subscribeStale } from "../../utils/offlineStore";
import "./OfflineBanner.css";

function durationLabel(minutes) {
 if (minutes < 60) {
  if (minutes === 1) return "1 minut";
  return `${minutes} ${minutes >= 20 ? "de minute" : "minute"}`;
 }
 const hours = Math.floor(minutes / 60);
 if (hours === 1) return "1 oră";
 return `${hours} ${hours >= 20 ? "de ore" : "ore"}`;
}

export default function OfflineBanner() {
 const dataTime = useSyncExternalStore(subscribeStale, getOldestStale);
 const [now, setNow] = useState(() => Date.now());

 useEffect(() => {
  const id = setInterval(() => setNow(Date.now()), 30000);
  return () => clearInterval(id);
 }, []);

 if (dataTime == null) return null;

 const minutes = Math.max(1, Math.floor((now - dataTime) / 60000));

 return (
  <div className="offline-banner" role="status">
   Mod Offline - date din urmă cu {durationLabel(minutes)}
  </div>
 );
}
