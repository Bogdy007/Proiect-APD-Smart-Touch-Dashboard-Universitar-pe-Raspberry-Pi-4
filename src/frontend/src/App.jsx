import DashboardGrid from "../components/DashboardGrid/DashboardGrid";
import StatusBar from "../components/StatusBar/StatusBar";
import WeatherWidget from "../components/WeatherWidget/WeatherWidget";
import NewsWidget from "../components/NewsWidget/NewsWidget";
import AlertBanner from "../components/AlertBanner/AlertBanner";
import PerformanceWidget from "../components/PerformanceWidget/PerformanceWidget";
import useTheme from "../hooks/useTheme";

const slot = (t) => <div style={{ padding: 12 }}>{t}</div>;

export default function App() {
 useTheme();

 return (
  <DashboardGrid
   statusBar={<StatusBar />}
   overlay={<AlertBanner />}
   widgets={[
    { id: "email", title: "Email", element: slot("EMAIL WIDGET") },
    { id: "weather", title: "Vreme", element: <WeatherWidget /> },
    { id: "news", title: "Știri", element: <NewsWidget /> },
    { id: "system", title: "Sistem", element: <PerformanceWidget /> },
   ]}
  />
 );
}
