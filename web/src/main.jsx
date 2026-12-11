import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { Provider } from "./state/store.jsx";
import { AuthProvider } from "./state/auth.jsx";
import App from "./App.jsx";
import "./styles/tokens.css";
import "./styles/app.css";

createRoot(document.getElementById("root")).render(
  <StrictMode><BrowserRouter><Provider><AuthProvider><App /></AuthProvider></Provider></BrowserRouter></StrictMode>
);
