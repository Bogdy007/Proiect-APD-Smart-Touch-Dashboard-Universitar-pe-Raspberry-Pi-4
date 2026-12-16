// În modul „auto”, tema de zi e activă între 07:00 și 19:00 (ora plăcii).
export const DAY_START_HOUR = 7;
export const DAY_END_HOUR = 19;

export function resolveTheme(choice, date = new Date()) {
 if (choice === "light" || choice === "dark" || choice === "contrast") return choice;
 const h = date.getHours();
 return h >= DAY_START_HOUR && h < DAY_END_HOUR ? "light" : "dark";
}
