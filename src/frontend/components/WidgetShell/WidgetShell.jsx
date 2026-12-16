import { ageLabel } from "../../utils/ageLabel";
import "./WidgetShell.css";

export default function WidgetShell({
 title,
 status,
 ageSeconds,
 emptyText,
 toolbar,
 actions,
 children,
}) {
 const age = ageLabel(ageSeconds);

 return (
  <div className="widget">
   <header className="widget__header">
    <h2 className="widget__title">{title}</h2>
    {status === "stale" && (
     <span className="widget__badge">Offline · {age}</span>
    )}
    {status === "live" && age && (
     <span className="widget__age">actualizat {age}</span>
    )}
    {actions && (status === "live" || status === "stale") && (
     <span className="widget__actions">{actions}</span>
    )}
   </header>
   
   <div className="widget__body">
    {toolbar && <div className="widget__toolbar">{toolbar}</div>}
    {status === "loading" && (
     <div className="widget__skeleton" aria-busy="true" />
    )}
    {status === "empty" && <p className="widget__msg">{emptyText}</p>}
    {status === "no-data" && (
     <p className="widget__msg">Date indisponibile — se reîncearcă automat</p>
    )}
    {(status === "live" || status === "stale") && children}
   </div>
  </div>
 );
}
