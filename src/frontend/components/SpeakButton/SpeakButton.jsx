import { speak, useSpeechAvailable } from "../../utils/speech";
import "./SpeakButton.css";

export function SpeakerIcon({ size = 22 }) {
 return (
  <svg
   width={size}
   height={size}
   viewBox="0 0 24 24"
   fill="none"
   stroke="currentColor"
   strokeWidth="2"
   strokeLinecap="round"
   strokeLinejoin="round"
   aria-hidden="true"
  >
   <path d="M11 5 6 9H2v6h4l5 4V5z" />
   <path d="M15.5 8.5a5 5 0 0 1 0 7M19 5a10 10 0 0 1 0 14" />
  </svg>
 );
}

/**
 * Buton „Citește cu voce tare”. Nu apare dacă dispozitivul nu are voci TTS.
 * `text` poate fi un șir sau o funcție (calculată la apăsare).
 */
export default function SpeakButton({ text, label = "Citește cu voce tare", className = "" }) {
 const available = useSpeechAvailable();
 if (!available) return null;

 return (
  <button
   type="button"
   className={`touch-target speak-btn ${className}`}
   aria-label={label}
   title={label}
   onClick={(e) => {
    e.stopPropagation();
    speak(typeof text === "function" ? text() : text);
   }}
  >
   <SpeakerIcon />
  </button>
 );
}
