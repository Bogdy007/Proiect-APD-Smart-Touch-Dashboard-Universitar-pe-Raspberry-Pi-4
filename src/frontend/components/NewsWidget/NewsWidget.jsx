import { useEffect, useState } from "react";
import useEnvelope from "../../hooks/useEnvelope";
import { ageLabel } from "../../utils/ageLabel";
import WidgetShell from "../WidgetShell/WidgetShell";
import SpeakButton from "../SpeakButton/SpeakButton";
import "./NewsWidget.css";

const fullDateFmt = new Intl.DateTimeFormat("ro-RO", {
 dateStyle: "long",
 timeStyle: "short",
});

const fmtDate = (value) => {
 const d = new Date(value);
 return Number.isNaN(d.getTime()) ? "" : fullDateFmt.format(d);
};

const relative = (value) => {
 const t = Date.parse(value);
 return Number.isNaN(t) ? "" : ageLabel((Date.now() - t) / 1000);
};

const domainOf = (url) => {
 try {
  return new URL(url).hostname.replace(/^www\./, "");
 } catch {
  return "";
 }
};

function normalize(d) {
 return (d?.items ?? []).map((n) => ({
  id: n.id,
  title: n.title,
  source: n.source_name,
  publishedAt: n.published_at,
  summary: n.summary,
  link: n.link,
 }));
}

function toList(json) {
 if (Array.isArray(json)) return json;
 const inner = json?.data ?? json;
 if (Array.isArray(inner)) return inner;
 return inner?.items ?? inner?.sources ?? [];
}

function useNewsSources() {
 const [sources, setSources] = useState([]);

 useEffect(() => {
  const controller = new AbortController();
  (async () => {
   try {
    const res = await fetch("/api/news/sources", { signal: controller.signal });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const list = toList(await res.json());
    setSources(
     list
      .filter((s) => s.enabled !== false)
      .map((s) => ({ id: s.id, name: s.name })),
    );
   } catch {
    /* fără surse: nu afișăm filtrul */
   }
  })();
  return () => controller.abort();
 }, []);

 return sources;
}

export default function NewsWidget() {
 const sources = useNewsSources();
 const [sourceId, setSourceId] = useState(null);
 const [selected, setSelected] = useState(null);

 const url = `/api/news?limit=30${sourceId ? `&source_id=${encodeURIComponent(sourceId)}` : ""}`;
 const { data, status, ageSeconds } = useEnvelope(url, {
  widget: "news",
  pollMs: 300000,
 });

 const items = status === "live" || status === "stale" ? normalize(data) : [];

 const pick = (id) => {
  setSourceId(id);
  setSelected(null);
 };

 const toolbar = sources.length > 1 && (
  <div className="news__pills" role="group" aria-label="Filtru după sursă">
   <button
    type="button"
    className={`touch-target news__pill${sourceId == null ? " is-active" : ""}`}
    aria-pressed={sourceId == null}
    onClick={() => pick(null)}
   >
    Toate
   </button>
   {sources.map((s) => (
    <button
     key={s.id}
     type="button"
     className={`touch-target news__pill${sourceId === s.id ? " is-active" : ""}`}
     aria-pressed={sourceId === s.id}
     onClick={() => pick(s.id)}
    >
     {s.name}
    </button>
   ))}
  </div>
 );

 return (
  <div className="news">
   <WidgetShell
    title="Știri"
    status={status}
    ageSeconds={ageSeconds}
    emptyText="Nicio știre"
    toolbar={toolbar}
   >
    <ul className="news__list">
     {items.map((n, i) => (
      <li key={n.id ?? i}>
       <button
        type="button"
        className="news__item"
        onClick={() => setSelected(n)}
       >
        <span className="news__title">{n.title}</span>
        <span className="news__meta">
         {[n.source, relative(n.publishedAt)].filter(Boolean).join(" · ")}
        </span>
       </button>
      </li>
     ))}
    </ul>
   </WidgetShell>

   {selected && (
    <article className="news__panel" aria-label="Rezumatul știrii">
     <header className="news__panel-head">
      <span className="news__meta">{selected.source}</span>
      <SpeakButton
       className="news__speak"
       text={`${selected.title}. ${(selected.summary ?? "").slice(0, 600)}`}
       label="Citește știrea"
      />
      <button
       type="button"
       className="touch-target news__close"
       onClick={() => setSelected(null)}
      >
       Închide
      </button>
     </header>
     <div className="news__panel-body">
      <h3 className="news__panel-title">{selected.title}</h3>
      <p className="news__meta">{fmtDate(selected.publishedAt)}</p>
      <p className="news__summary">{(selected.summary ?? "").slice(0, 600)}</p>
      <p className="news__meta">{domainOf(selected.link)}</p>
     </div>
    </article>
   )}
  </div>
 );
}
