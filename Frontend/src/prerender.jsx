import { renderToString } from "react-dom/server";
import { StaticRouter } from "react-router-dom";
import App from "./App.jsx";
import { AuthProvider } from "./context/AuthContext";
import { PreferencesProvider } from "./context/PreferencesContext";

// The home page as HTML. Used only by scripts/prerender.mjs, during the build.
export function renderHome() {
  return renderToString(
    <StaticRouter location="/">
      <PreferencesProvider>
        <AuthProvider>
          <App />
        </AuthProvider>
      </PreferencesProvider>
    </StaticRouter>
  );
}
