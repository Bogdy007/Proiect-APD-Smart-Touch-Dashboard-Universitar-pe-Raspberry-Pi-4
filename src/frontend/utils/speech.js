// Sinteză vocală (TTS) prin Web Speech API din browser.
// Pe Raspberry Pi, Chromium are nevoie de speech-dispatcher + espeak-ng și de
// flag-ul --enable-speech-dispatcher; fără voci instalate, butoanele de citire nu apar.
import { useEffect, useState } from "react";

const synth = typeof window !== "undefined" ? window.speechSynthesis : undefined;

function pickVoice() {
 const voices = synth?.getVoices() ?? [];
 return (
  voices.find((v) => v.lang?.toLowerCase().startsWith("ro")) ??
  voices.find((v) => v.default) ??
  voices[0] ??
  null
 );
}

export function speak(text) {
 if (!synth || !text) return false;
 synth.cancel();
 const u = new SpeechSynthesisUtterance(text);
 const voice = pickVoice();
 if (voice) u.voice = voice;
 u.lang = voice?.lang ?? "ro-RO";
 u.rate = 0.95;
 synth.speak(u);
 return true;
}

export function stopSpeaking() {
 synth?.cancel();
}

/** true dacă există cel puțin o voce (vocile se încarcă asincron în Chromium). */
export function useSpeechAvailable() {
 const [available, setAvailable] = useState(() => (synth?.getVoices().length ?? 0) > 0);

 useEffect(() => {
  if (!synth) return undefined;
  const update = () => setAvailable(synth.getVoices().length > 0);
  synth.addEventListener("voiceschanged", update);
  return () => synth.removeEventListener("voiceschanged", update);
 }, []);

 return available;
}

/** Vorbește în română: temperaturile rotunjite și fără simboluri. */
export const degrees = (v) => {
 if (v == null) return "";
 const n = Math.round(v);
 return n < 0 ? `minus ${-n} grade` : `${n} ${n === 1 ? "grad" : "grade"}`;
};

export function weatherSentence(data) {
 const c = data?.current;
 if (!c || c.condition === "unknown") return "";
 const today = data.daily?.[0];
 const parts = [
  `Vremea în ${data.location_name ?? "oraș"}: ${c.description}, ${degrees(c.temperature_c)}`,
  `se simte ca ${degrees(c.feels_like_c)}`,
  `vânt ${Math.round(c.wind_kmh)} kilometri pe oră`,
 ];
 if (today?.temperature_min_c != null && today?.temperature_max_c != null) {
  parts.push(
   `astăzi între ${degrees(today.temperature_min_c)} și ${degrees(today.temperature_max_c)}`,
  );
 }
 return `${parts.join(", ")}.`;
}
