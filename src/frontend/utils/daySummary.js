import { weatherSentence } from "./speech";

async function getData(url) {
 try {
  const res = await fetch(url);
  if (!res.ok) return null;
  return (await res.json())?.data ?? null;
 } catch {
  return null;
 }
}

/** Rezumatul zilei: vremea, emailurile necitite și primele titluri de știri. */
export async function buildDaySummary() {
 const [weather, email, news] = await Promise.all([
  getData("/api/weather"),
  getData("/api/email?limit=50"),
  getData("/api/news?limit=3"),
 ]);

 const parts = [];
 const w = weatherSentence(weather);
 if (w) parts.push(w);

 if (email) {
  const n = email.unread_count ?? 0;
  const urgent = (email.items ?? []).filter((e) => e.is_priority && !e.is_read).length;
  parts.push(
   n === 0
    ? "Nu aveți emailuri necitite."
    : `Aveți ${n} ${n === 1 ? "email necitit" : "emailuri necitite"}${
       urgent ? `, dintre care ${urgent} ${urgent === 1 ? "important" : "importante"}` : ""
      }.`,
  );
 }

 const titles = (news?.items ?? []).map((n) => n.title).filter(Boolean);
 if (titles.length) parts.push(`Știrile zilei: ${titles.join(". ")}.`);

 return parts.length ? parts.join(" ") : "Datele nu sunt disponibile momentan.";
}
