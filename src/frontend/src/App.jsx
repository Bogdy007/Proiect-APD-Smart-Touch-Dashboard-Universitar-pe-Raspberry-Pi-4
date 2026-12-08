import DashboardGrid from "../components/DashboardGrid/DashboardGrid";
import StatusBar from "../components/StatusBar/StatusBar";
import WeatherWidget from "../components/WeatherWidget/WeatherWidget";
import NewsWidget from "../components/NewsWidget/NewsWidget";

const slot = (t) => <div style={{ padding: 12 }}>{t}</div>;

export default function App() {
 return (
  <DashboardGrid
   statusBar={<StatusBar />}
   widgets={[
    { id: "email", title: "Email", element: slot("EMAIL WIDGET") },
    { id: "weather", title: "Vreme", element: <WeatherWidget /> },
    { id: "news", title: "Știri", element: <NewsWidget /> },
    { id: "system", title: "Sistem", element: slot("SYSTEM WIDGET") },
   ]}
  />
 );
}
