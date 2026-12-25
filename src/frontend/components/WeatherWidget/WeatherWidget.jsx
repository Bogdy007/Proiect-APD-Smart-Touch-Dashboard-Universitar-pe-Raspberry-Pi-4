import useEnvelope from "../../hooks/useEnvelope";
import WidgetShell from "../WidgetShell/WidgetShell";
import WeatherIcon from "./WeatherIcon";
import SpeakButton from "../SpeakButton/SpeakButton";
import { weatherSentence } from "../../utils/speech";
import "./WeatherWidget.css";

const hourFmt = new Intl.DateTimeFormat("ro-RO", {
 hour: "2-digit",
 minute: "2-digit",
 hour12: false,
});
const dayFmt = new Intl.DateTimeFormat("ro-RO", { weekday: "short" });

const deg = (v) => (v == null ? "–" : `${Math.round(v)}°`);

const fmt = (formatter, value) => {
 const d = new Date(value);
 return Number.isNaN(d.getTime()) ? "–" : formatter.format(d);
};

const isPlaceholder = (data, meta) =>
 data == null ||
 (meta?.is_stale === true && data.current?.condition === "unknown");

function normalize(d) {
 const c = d.current ?? {};
 return {
  location: d.location_name,
  current: {
   temp: c.temperature_c,
   feels: c.feels_like_c,
   humidity: c.humidity_pct,
   wind: c.wind_kmh,
   condition: c.condition,
   description: c.description,
  },
  hourly: (d.hourly ?? []).slice(0, 12).map((h) => ({
   time: h.time,
   temp: h.temperature_c,
   condition: h.condition,
  })),
  daily: (d.daily ?? []).slice(0, 5).map((x) => ({
   date: x.time,
   min: x.temperature_min_c,
   max: x.temperature_max_c,
   condition: x.condition,
   precip: x.precipitation_pct,
  })),
 };
}

export default function WeatherWidget() {
 const { data, status, ageSeconds } = useEnvelope("/api/weather", {
  widget: "weather",
  pollMs: 600000,
  isEmpty: isPlaceholder,
 });

 const w = status === "live" || status === "stale" ? normalize(data) : null;
 const title = w?.location ? `Vreme · ${w.location}` : "Vreme";

 return (
  <WidgetShell
   title={title}
   status={status}
   ageSeconds={ageSeconds}
   emptyText="Fără date meteo"
   actions={
    <SpeakButton text={() => weatherSentence(data)} label="Citește vremea" />
   }
  >
   {w && (
    <>
     <section className="weather__now">
      <div className="weather__main">
       <div className="weather__primary">
        <WeatherIcon condition={w.current.condition} size={48} />
        <span className="weather__temp">{deg(w.current.temp)}</span>
       </div>
       <span className="weather__desc">{w.current.description}</span>
      </div>
      <div className="weather__details">
       <span>Se simte ca {deg(w.current.feels)}</span>
       <span>Umiditate {w.current.humidity}%</span>
       <span>Vânt {Math.round(w.current.wind)} km/h</span>
      </div>
     </section>

     <ul className="weather__hourly" aria-label="Prognoză pe ore">
      {w.hourly.map((h, i) => (
       <li key={h.time ?? i} className="weather__hour">
        <span className="weather__muted">{fmt(hourFmt, h.time)}</span>
        <WeatherIcon condition={h.condition} size={24} />
        <span>{deg(h.temp)}</span>
       </li>
      ))}
     </ul>

     <ul className="weather__daily" aria-label="Prognoză pe zile">
      {w.daily.map((d, i) => (
       <li key={d.date ?? i} className="weather__day">
        <span className="weather__dayname">{fmt(dayFmt, d.date)}</span>
        <WeatherIcon condition={d.condition} size={24} />
        <span className="weather__precip weather__muted">
         {d.precip != null ? `${Math.round(d.precip)}%` : ""}
        </span>
        <span className="weather__range">
         <span className="weather__muted">{deg(d.min)}</span> / {deg(d.max)}
        </span>
       </li>
      ))}
     </ul>
    </>
   )}
  </WidgetShell>
 );
}
