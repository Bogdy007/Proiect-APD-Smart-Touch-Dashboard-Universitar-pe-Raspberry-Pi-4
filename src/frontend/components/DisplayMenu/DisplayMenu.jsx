import { useEffect, useRef, useState } from "react";
import { usePreference } from "../../utils/preferences";
import { speak, stopSpeaking, useSpeechAvailable } from "../../utils/speech";
import { buildDaySummary } from "../../utils/daySummary";
import { SpeakerIcon } from "../SpeakButton/SpeakButton";
import "./DisplayMenu.css";

const THEMES = [
 { id: "auto", label: "Auto", hint: "zi 07–19" },
 { id: "light", label: "Zi" },
 { id: "dark", label: "Noapte" },
 { id: "contrast", label: "Contrast" },
];

function PaletteIcon() {
 return (
  <svg
   width="24"
   height="24"
   viewBox="0 0 24 24"
   fill="none"
   stroke="currentColor"
   strokeWidth="2"
   strokeLinecap="round"
   strokeLinejoin="round"
   aria-hidden="true"
  >
   <circle cx="12" cy="12" r="9" />
   <path d="M12 3a9 9 0 0 0 0 18z" fill="currentColor" />
  </svg>
 );
}

/** Butonul „Afișare” din bara de stare: temă, sunetul alertelor, rezumat vocal. */
export default function DisplayMenu() {
 const [open, setOpen] = useState(false);
 const [theme, setTheme] = usePreference("theme");
 const [sound, setSound] = usePreference("alertSound");
 const [reading, setReading] = useState(false);
 const canSpeak = useSpeechAvailable();
 const ref = useRef(null);

 // Închide meniul la atingere în afara lui.
 useEffect(() => {
  if (!open) return undefined;
  const onDown = (e) => {
   if (ref.current && !ref.current.contains(e.target)) setOpen(false);
  };
  document.addEventListener("pointerdown", onDown);
  return () => document.removeEventListener("pointerdown", onDown);
 }, [open]);

 const readSummary = async () => {
  setReading(true);
  speak(await buildDaySummary());
  setReading(false);
 };

 return (
  <div className="display-menu" ref={ref}>
   <button
    type="button"
    className="touch-target status-bar__btn"
    aria-label="Afișare"
    aria-expanded={open}
    onClick={() => setOpen((v) => !v)}
   >
    <PaletteIcon />
   </button>

   {open && (
    <div className="display-menu__panel" role="dialog" aria-label="Afișare">
     <p className="display-menu__label">Temă</p>
     <div className="display-menu__row" role="radiogroup" aria-label="Temă">
      {THEMES.map((t) => (
       <button
        key={t.id}
        type="button"
        role="radio"
        aria-checked={theme === t.id}
        className={`touch-target display-menu__opt${theme === t.id ? " is-active" : ""}`}
        onClick={() => setTheme(t.id)}
       >
        <span>{t.label}</span>
        {t.hint && <small>{t.hint}</small>}
       </button>
      ))}
     </div>

     <p className="display-menu__label">Notificări</p>
     <button
      type="button"
      role="switch"
      aria-checked={sound}
      className={`touch-target display-menu__switch${sound ? " is-active" : ""}`}
      onClick={() => setSound(!sound)}
     >
      Sunet la alerte: {sound ? "pornit" : "oprit"}
     </button>

     <p className="display-menu__label">Voce</p>
     {canSpeak ? (
      <div className="display-menu__row">
       <button
        type="button"
        className="touch-target display-menu__wide"
        disabled={reading}
        onClick={readSummary}
       >
        <SpeakerIcon />
        {reading ? "Se pregătește…" : "Citește rezumatul zilei"}
       </button>
       <button type="button" className="touch-target display-menu__opt" onClick={stopSpeaking}>
        Stop
       </button>
      </div>
     ) : (
      <p className="display-menu__note">Citirea cu voce tare nu e disponibilă pe acest dispozitiv.</p>
     )}
    </div>
   )}
  </div>
 );
}
