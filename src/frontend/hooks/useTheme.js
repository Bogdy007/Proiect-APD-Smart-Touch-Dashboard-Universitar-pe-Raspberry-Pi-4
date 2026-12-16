import { useEffect, useState } from "react";
import { usePreference } from "../utils/preferences";
import { resolveTheme } from "../utils/theme";

/** Aplică tema pe <html data-theme="…"> și o reevaluează în fiecare minut. */
export default function useTheme() {
 const [choice] = usePreference("theme");
 const [now, setNow] = useState(() => new Date());

 useEffect(() => {
  const id = setInterval(() => setNow(new Date()), 60000);
  return () => clearInterval(id);
 }, []);

 const theme = resolveTheme(choice, now);

 useEffect(() => {
  document.documentElement.dataset.theme = theme;
 }, [theme]);

 return theme;
}
