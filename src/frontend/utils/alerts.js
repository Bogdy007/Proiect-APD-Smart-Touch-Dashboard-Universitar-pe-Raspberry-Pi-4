// Notificări inteligente (funcționalitate opțională, secțiunea 13):
// avertizări de vreme severă și emailuri importante necitite.
// Funcții pure: primesc datele din API și întorc lista de alerte de afișat.

export const WEATHER_RULES = {
 windKmh: 55, // vânt puternic (rafale periculoase)
 frostC: -15, // ger
 heatC: 35, // caniculă
 stormHours: 6, // furtună în următoarele N ore
};

const dayKey = (date) => date.toISOString().slice(0, 10);

/**
 * @param {object|null} weather  WeatherData (envelope.data de la /api/weather)
 * @param {Date} now
 * @returns {{id:string, kind:"weather", level:"warning"|"urgent", title:string, text:string}[]}
 */
export function weatherAlerts(weather, now = new Date()) {
 const c = weather?.current;
 if (!c || c.condition === "unknown") return [];

 const day = dayKey(now);
 const alerts = [];
 const add = (code, level, title, text) =>
  alerts.push({ id: `weather:${code}:${day}`, kind: "weather", level, title, text });

 const horizon = now.getTime() + WEATHER_RULES.stormHours * 3600 * 1000;
 const stormSoon = (weather.hourly ?? []).some((h) => {
  const t = Date.parse(h.time);
  return h.condition === "thunderstorm" && t >= now.getTime() - 3600 * 1000 && t <= horizon;
 });

 if (c.condition === "thunderstorm") {
  add("storm", "urgent", "Furtună acum", "Este furtună în zonă. Evitați deplasările neesențiale.");
 } else if (stormSoon) {
  add(
   "storm-soon",
   "warning",
   "Furtună în următoarele ore",
   `Prognoza indică furtună în următoarele ${WEATHER_RULES.stormHours} ore.`,
  );
 }

 if (c.wind_kmh >= WEATHER_RULES.windKmh) {
  add("wind", "urgent", "Vânt puternic", `Vânt de ${Math.round(c.wind_kmh)} km/h.`);
 }
 if (c.temperature_c <= WEATHER_RULES.frostC) {
  add("frost", "warning", "Ger", `Temperatura este ${Math.round(c.temperature_c)}°.`);
 }
 if (c.temperature_c >= WEATHER_RULES.heatC) {
  add("heat", "warning", "Caniculă", `Temperatura este ${Math.round(c.temperature_c)}°.`);
 }

 return alerts;
}

/**
 * Emailuri marcate prioritare și încă necitite.
 * @param {object|null} emailList  EmailList (envelope.data de la /api/email?filter=priority)
 */
export function emailAlerts(emailList) {
 return (emailList?.items ?? [])
  .filter((e) => e.is_priority && !e.is_read)
  .map((e) => ({
   id: `email:${e.id}`,
   kind: "email",
   level: "urgent",
   title: `Email important de la ${e.sender_name || e.sender_address}`,
   text: e.subject,
  }));
}

/** Urgentele primele, apoi avertizările; ordinea din fiecare grup se păstrează. */
export function sortAlerts(alerts) {
 const rank = { urgent: 0, warning: 1 };
 return [...alerts].sort((a, b) => rank[a.level] - rank[b.level]);
}
