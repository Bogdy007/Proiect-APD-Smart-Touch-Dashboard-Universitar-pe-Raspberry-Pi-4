// Semnal sonor scurt pentru alerte, generat cu Web Audio (fără fișiere audio).
// Browserul pornește sunetul doar după prima atingere a ecranului; până atunci
// alerta rămâne doar vizuală.

let ctx = null;

export function playChime(level = "warning") {
 try {
  ctx ??= new AudioContext();
  if (ctx.state === "suspended") ctx.resume();
  const notes = level === "urgent" ? [880, 660, 880] : [660, 880];
  const start = ctx.currentTime + 0.02;
  notes.forEach((freq, i) => {
   const osc = ctx.createOscillator();
   const gain = ctx.createGain();
   osc.type = "sine";
   osc.frequency.value = freq;
   const t = start + i * 0.18;
   gain.gain.setValueAtTime(0.0001, t);
   gain.gain.exponentialRampToValueAtTime(0.25, t + 0.02);
   gain.gain.exponentialRampToValueAtTime(0.0001, t + 0.16);
   osc.connect(gain).connect(ctx.destination);
   osc.start(t);
   osc.stop(t + 0.17);
  });
 } catch {
  /* fără ieșire audio: alerta rămâne vizuală */
 }
}
