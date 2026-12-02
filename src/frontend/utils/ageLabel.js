const dayFmt = new Intl.DateTimeFormat("ro-RO", {
 day: "numeric",
 month: "short",
});

export function ageLabel(ageSeconds, now = new Date()) {
 if (ageSeconds == null) return "";
 if (ageSeconds < 60) return "acum";

 const minutes = Math.floor(ageSeconds / 60);
 if (minutes < 60) return `acum ${minutes} min`;

 const hours = Math.floor(minutes / 60);
 if (hours < 24) return `acum ${hours} h`;

 return dayFmt.format(new Date(now.getTime() - ageSeconds * 1000));
}
