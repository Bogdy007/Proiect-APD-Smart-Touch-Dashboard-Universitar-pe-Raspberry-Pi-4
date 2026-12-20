import useAlerts from "../../hooks/useAlerts";
import SpeakButton from "../SpeakButton/SpeakButton";
import "./AlertBanner.css";

function AlertIcon({ kind }) {
 return (
  <svg
   width="28"
   height="28"
   viewBox="0 0 24 24"
   fill="none"
   stroke="currentColor"
   strokeWidth="2"
   strokeLinecap="round"
   strokeLinejoin="round"
   aria-hidden="true"
  >
   {kind === "email" ? (
    <>
     <rect x="3" y="5" width="18" height="14" rx="2" />
     <path d="m3 7 9 6 9-6" />
    </>
   ) : (
    <>
     <path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z" />
     <path d="M12 9v4M12 17h.01" />
    </>
   )}
  </svg>
 );
}

/** Banda de notificări de sub bara de stare: o alertă o dată, cea mai urgentă prima. */
export default function AlertBanner() {
 const { alerts, dismiss } = useAlerts();

 if (alerts.length === 0) return null;
 const a = alerts[0];
 const more = alerts.length - 1;

 return (
  <div className={`alert alert--${a.level}`} role="alert">
   <span className="alert__icon">
    <AlertIcon kind={a.kind} />
   </span>
   <div className="alert__text">
    <strong className="alert__title">{a.title}</strong>
    <span className="alert__body">{a.text}</span>
   </div>
   {more > 0 && <span className="alert__more">+{more}</span>}
   <SpeakButton text={`${a.title}. ${a.text}`} label="Citește alerta" />
   <button type="button" className="touch-target alert__btn" onClick={() => dismiss(a.id)}>
    Am văzut
   </button>
  </div>
 );
}
