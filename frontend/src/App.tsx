import { lazy, Suspense } from "react";
import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import { AppLayout } from "./layouts/AppLayout";
import { DataProvider } from "./hooks/useInventoryData";
import { ToastProvider } from "./hooks/useToast";
import { PageSkeleton } from "./components/Common";

// Pages load on demand: landing visitors don't download the charting library, and
// dashboard users don't download the landing page's animation library.
const Landing = lazy(() => import("./pages/Landing").then((m) => ({ default: m.Landing })));
const DemoPage = lazy(() => import("./pages/Landing").then((m) => ({ default: m.DemoPage })));
const Overview = lazy(() => import("./pages/Overview").then((m) => ({ default: m.Overview })));
const Inventory = lazy(() => import("./pages/Inventory").then((m) => ({ default: m.Inventory })));
const DetectionCentre = lazy(() => import("./pages/DetectionCentre").then((m) => ({ default: m.DetectionCentre })));
const Alerts = lazy(() => import("./pages/Alerts").then((m) => ({ default: m.Alerts })));
const Reports = lazy(() => import("./pages/Reports").then((m) => ({ default: m.Reports })));
const Settings = lazy(() => import("./pages/Settings").then((m) => ({ default: m.Settings })));

function NotFound() {
  return (
    <section className="panel max-w-xl px-6 py-8">
      <h2 className="text-lg font-semibold">This page does not exist</h2>
      <p className="mt-2 text-ink-soft">The link may be out of date.</p>
      <Link to="/overview" className="btn-primary mt-4">
        Go to overview
      </Link>
    </section>
  );
}

const page = (el: JSX.Element) => <Suspense fallback={<PageSkeleton />}>{el}</Suspense>;

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <DataProvider>
          <Routes>
            <Route index element={<Suspense fallback={null}>{<Landing />}</Suspense>} />
            <Route path="demo" element={<Suspense fallback={null}>{<DemoPage />}</Suspense>} />
            <Route element={<AppLayout />}>
              <Route path="overview" element={page(<Overview />)} />
              <Route path="inventory" element={page(<Inventory />)} />
              <Route path="detection" element={page(<DetectionCentre />)} />
              <Route path="alerts" element={page(<Alerts />)} />
              <Route path="reports" element={page(<Reports />)} />
              <Route path="settings" element={page(<Settings />)} />
              <Route path="*" element={<NotFound />} />
            </Route>
          </Routes>
        </DataProvider>
      </ToastProvider>
    </BrowserRouter>
  );
}
