import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout/Layout";
import ChatArea from "./components/ChatArea/ChatArea";
import About from "./components/About/About";
import Auth from "./components/Auth/Auth";
import RegisterWizard from "./components/Auth/RegisterWizard";
import Dashboard from "./components/Dashboard/Dashboard";
import Overview from "./components/Dashboard/Overview";
import Bookings from "./components/Dashboard/Bookings";
import Leads from "./components/Dashboard/Leads";
import Conversations from "./components/Dashboard/Conversations";
import Knowledge from "./components/Dashboard/Knowledge";
import Products from "./components/Dashboard/Products";
import Settings from "./components/Dashboard/Settings";
import Widget from "./components/Dashboard/Widget";
import Integrations from "./components/Dashboard/Integrations";
import Admin from "./components/Admin/Admin";
import AccessibilityStatement from "./components/Accessibility/AccessibilityStatement";
import Privacy from "./components/Legal/Privacy";
import Terms from "./components/Legal/Terms";

export default function App() {
  return (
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
  );
}
