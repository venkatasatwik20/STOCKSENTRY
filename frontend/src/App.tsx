import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import { AppLayout } from "./layouts/AppLayout";
import { DataProvider } from "./hooks/useInventoryData";
import { ToastProvider } from "./hooks/useToast";
import { Overview } from "./pages/Overview";
import { Inventory } from "./pages/Inventory";
import { DetectionCentre } from "./pages/DetectionCentre";
import { Alerts } from "./pages/Alerts";
import { Reports } from "./pages/Reports";
import { Settings } from "./pages/Settings";

function NotFound() {
  return (
    <section className="panel max-w-xl px-6 py-8">
      <h2 className="text-lg font-semibold">This page does not exist</h2>
      <p className="mt-2 text-ink-soft">The link may be out of date.</p>
      <Link to="/" className="btn-primary mt-4">
        Go to overview
      </Link>
    </section>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <DataProvider>
          <Routes>
            <Route element={<AppLayout />}>
              <Route index element={<Overview />} />
              <Route path="inventory" element={<Inventory />} />
              <Route path="detection" element={<DetectionCentre />} />
              <Route path="alerts" element={<Alerts />} />
              <Route path="reports" element={<Reports />} />
              <Route path="settings" element={<Settings />} />
              <Route path="*" element={<NotFound />} />
            </Route>
          </Routes>
        </DataProvider>
      </ToastProvider>
    </BrowserRouter>
  );
}
