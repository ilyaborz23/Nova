import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout/Layout";
import About from "./components/About/About";

const ChatArea = lazy(() => import("./components/ChatArea/ChatArea"));
const Auth = lazy(() => import("./components/Auth/Auth"));
const RegisterWizard = lazy(() => import("./components/Auth/RegisterWizard"));
const Dashboard = lazy(() => import("./components/Dashboard/Dashboard"));
const Overview = lazy(() => import("./components/Dashboard/Overview"));
const Bookings = lazy(() => import("./components/Dashboard/Bookings"));
const Leads = lazy(() => import("./components/Dashboard/Leads"));
const Conversations = lazy(() => import("./components/Dashboard/Conversations"));
const Knowledge = lazy(() => import("./components/Dashboard/Knowledge"));
const Products = lazy(() => import("./components/Dashboard/Products"));
const Settings = lazy(() => import("./components/Dashboard/Settings"));
const Widget = lazy(() => import("./components/Dashboard/Widget"));
const Integrations = lazy(() => import("./components/Dashboard/Integrations"));
const Admin = lazy(() => import("./components/Admin/Admin"));
const AccessibilityStatement = lazy(() => import("./components/Accessibility/AccessibilityStatement"));
const Privacy = lazy(() => import("./components/Legal/Privacy"));
const Terms = lazy(() => import("./components/Legal/Terms"));

export default function App() {
  return (
    <Suspense fallback={<progress />}>
      <Routes>
        {/* Customers' chat: no menu, also shown inside the widget iframe */}
        <Route path="/chat/:slug" element={<ChatArea />} />

        <Route element={<Layout />}>
          <Route path="/" element={<About />} />
          <Route path="/login" element={<Auth mode="login" />} />
          <Route path="/register" element={<RegisterWizard />} />
          <Route path="/dashboard" element={<Dashboard />}>
            <Route index element={<Overview />} />
            <Route path="bookings" element={<Bookings />} />
            <Route path="leads" element={<Leads />} />
            <Route path="conversations" element={<Conversations />} />
            <Route path="products" element={<Products />} />
            <Route path="knowledge" element={<Knowledge />} />
            <Route path="settings" element={<Settings />} />
            <Route path="widget" element={<Widget />} />
            <Route path="integrations" element={<Integrations />} />
          </Route>
          <Route path="/admin" element={<Admin />} />
          <Route path="/accessibility" element={<AccessibilityStatement />} />
          <Route path="/privacy" element={<Privacy />} />
          <Route path="/terms" element={<Terms />} />
          <Route path="*" element={<Navigate to="/" />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
