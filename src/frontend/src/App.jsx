import DashboardGrid from "../components/DashboardGrid/DashboardGrid";
import StatusBar from "../components/StatusBar/StatusBar";
import AlertBanner from "../components/AlertBanner/AlertBanner";
import useTheme from "../hooks/useTheme";
import useDashboardConfig from "../hooks/useDashboardConfig";
import { visibleWidgets } from "../components/WidgetRegistry/WidgetRegistry";
import OfflineBanner from "../components/OfflineBanner/OfflineBanner";

export default function App() {
 useTheme();
 const config = useDashboardConfig();

 return (
  <DashboardGrid
   statusBar={<StatusBar />}
   banner={
    <>
     <OfflineBanner />
     <AlertBanner />
    </>
   }
   widgets={visibleWidgets(config)}
  />
 );
}
