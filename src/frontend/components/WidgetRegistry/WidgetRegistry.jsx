import WeatherWidget from "../WeatherWidget/WeatherWidget";
import NewsWidget from "../NewsWidget/NewsWidget";
import PerformanceWidget from "../PerformanceWidget/PerformanceWidget";

const placeholder = (text) => <div style={{ padding: 12 }}>{text}</div>;

const REGISTRY = {
 email: { title: "Email", render: () => placeholder("EMAIL WIDGET") },
 weather: { title: "Vreme", render: () => <WeatherWidget /> },
 news: { title: "Știri", render: () => <NewsWidget /> },
 system: { title: "Sistem", render: () => <PerformanceWidget /> },
};

const DEFAULT_WIDGETS = [
 { type: "email", enabled: true, position: 0 },
 { type: "weather", enabled: true, position: 1 },
 { type: "news", enabled: true, position: 2 },
 { type: "system", enabled: true, position: 3 },
];

export function visibleWidgets(config) {
 return (config?.widgets ?? DEFAULT_WIDGETS)
  .filter((w) => w.enabled && REGISTRY[w.type])
  .sort((a, b) => a.position - b.position)
  .map((w) => ({
   id: w.type,
   title: REGISTRY[w.type].title,
   element: REGISTRY[w.type].render(),
  }));
}
