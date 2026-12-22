import { useEffect, useRef, useState } from "react";
import WidgetShell from "../WidgetShell/WidgetShell";
import {
 clampPct,
 formatLatency,
 hitRatePct,
 orderedSources,
 ramUsage,
 sourceHealth,
 tempLevel,
} from "../../utils/performance";
import "./PerformanceWidget.css";

// Metricile plăcii se schimbă des; telemetria vine în același răspuns.
const POLL_MS = 5000;

/** Citește /api/system/telemetry periodic. Păstrează ultimele date dacă o cerere eșuează. */
function useTelemetry() {
 const [state, setState] = useState({ data: null, fetchedAt: null, failed: false, ageSeconds: null });
 const alive = useRef(true);

 useEffect(() => {
  alive.current = true;
  let timer;
  const load = async () => {
   try {
    const res = await fetch("/api/system/telemetry");
    if (!res.ok) throw new Error(String(res.status));
    const data = await res.json();
    if (alive.current) setState({ data, fetchedAt: Date.now(), failed: false, ageSeconds: null });
   } catch {
    if (alive.current) {
     const now = Date.now();
     setState((s) => ({
      ...s,
      failed: true,
      ageSeconds: s.fetchedAt ? Math.round((now - s.fetchedAt) / 1000) : null,
     }));
    }
   } finally {
    if (alive.current) timer = setTimeout(load, POLL_MS);
   }
  };
  load();
  return () => {
   alive.current = false;
   clearTimeout(timer);
  };
 }, []);

 return state;
}

function Meter({ label, value, pct, level = "normal" }) {
 return (
  <div className={`perf__meter perf__meter--${level}`}>
   <span className="perf__label">{label}</span>
   <span className="perf__value">{value}</span>
   {pct != null && (
    <span className="perf__bar" aria-hidden="true">
     <span style={{ width: `${pct}%` }} />
    </span>
   )}
  </div>
 );
}

export default function PerformanceWidget() {
 const { data, failed, ageSeconds } = useTelemetry();
 const sys = data?.system;

 let status = "loading";
 if (sys) status = failed ? "stale" : "live";
 else if (failed) status = "no-data";

 const level = tempLevel(sys?.cpu_temp_c);
 const ram = sys ? ramUsage(sys.ram_used_mb, sys.ram_total_mb) : null;
 const cpu = sys ? clampPct(sys.cpu_load_pct) : 0;

 return (
  <WidgetShell title="Sistem" status={status} ageSeconds={ageSeconds}>
   {sys && (
    <div className="perf">
     <div className="perf__meters">
      <Meter
       label="Temp. CPU"
       value={sys.cpu_temp_c == null ? "n/a" : `${Math.round(sys.cpu_temp_c)} °C`}
       level={level === "unknown" ? "normal" : level}
      />
      <Meter label="CPU" value={`${Math.round(cpu)}%`} pct={cpu} level={cpu >= 90 ? "warning" : "normal"} />
      <Meter label="RAM (MB)" value={ram.short} pct={ram.pct} level={ram.pct >= 90 ? "warning" : "normal"} />
      <div className={`perf__net ${sys.online ? "is-online" : "is-offline"}`}>
       <span className="perf__dot" aria-hidden="true" />
       {sys.online ? "Online" : "Offline"}
      </div>
     </div>

     <table className="perf__table">
      <thead>
       <tr>
        <th scope="col">Sursă</th>
        <th scope="col">Latență</th>
        <th scope="col">Hit rate</th>
        <th scope="col">Stare</th>
       </tr>
      </thead>
      <tbody>
       {orderedSources(data.sources).map(({ id, label, data: s }) => {
        const health = sourceHealth(s);
        const hit = hitRatePct(s);
        return (
         <tr key={id}>
          <th scope="row">{label}</th>
          <td>{formatLatency(s?.avg_latency_ms)}</td>
          <td>{hit == null ? "–" : `${hit}%`}</td>
          <td className={`perf__health perf__health--${health}`}>
           {health === "failing"
            ? `${s.consecutive_failures} ${s.consecutive_failures === 1 ? "eroare" : "erori"}`
            : health === "ok"
             ? "OK"
             : "–"}
          </td>
         </tr>
        );
       })}
      </tbody>
     </table>
    </div>
   )}
  </WidgetShell>
 );
}
