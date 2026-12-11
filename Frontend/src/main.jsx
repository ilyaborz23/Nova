import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App.jsx";
import { AuthProvider } from "./context/AuthContext";
import { PreferencesProvider } from "./context/PreferencesContext";
import "./index.css";

// Only the chat may be shown inside another site (the widget's iframe). Any other page in a frame
// (e.g. the dashboard on a stranger's site, to trick the owner into clicking) is not shown.
const framed = window.top !== window.self && !window.location.pathname.startsWith("/chat/");
if (framed) {
  document.body.textContent = "";
} else createRoot(document.getElementById("root")).render(
  <StrictMode>
    <BrowserRouter>
      <PreferencesProvider>
        <AuthProvider>
          <App />
        </AuthProvider>
      </PreferencesProvider>
    </BrowserRouter>
  </StrictMode>
);
