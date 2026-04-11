import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./index.css";

const PUBLISHABLE_KEY = import.meta.env.VITE_CLERK_PUBLISHABLE_KEY;
const hasValidKey = PUBLISHABLE_KEY && PUBLISHABLE_KEY.startsWith("pk_");

if (!hasValidKey) {
  console.warn("No valid Clerk key — running in dev mode without auth.");
}

async function mount() {
  let Wrapper = ({ children }) => children;

  if (hasValidKey) {
    try {
      const { ClerkProvider } = await import("@clerk/clerk-react");
      Wrapper = ({ children }) => (
        <ClerkProvider publishableKey={PUBLISHABLE_KEY}>{children}</ClerkProvider>
      );
    } catch (e) {
      console.warn("Clerk failed to load:", e);
    }
  }

  ReactDOM.createRoot(document.getElementById("root")).render(
    <React.StrictMode>
      <Wrapper>
        <App />
      </Wrapper>
    </React.StrictMode>
  );
}

mount();
