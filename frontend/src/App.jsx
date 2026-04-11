import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";

import Login from "./pages/Login";
import Onboarding from "./pages/Onboarding";
import Dashboard from "./pages/Dashboard";
import Forecast from "./pages/Forecast";
import PurchaseOrders from "./pages/PurchaseOrders";
import Suppliers from "./pages/Suppliers";
import OCRUpload from "./pages/OCRUpload";
import Layout from "./components/Layout";

const hasClerk = !!(import.meta.env.VITE_CLERK_PUBLISHABLE_KEY?.startsWith("pk_"));

function ProtectedRoute({ children }) {
  if (!hasClerk) {
    // Dev mode — skip auth
    return children;
  }

  // Dynamic Clerk guards — only used when Clerk is loaded
  try {
    const { SignedIn, SignedOut, RedirectToSignIn } = require("@clerk/clerk-react");
    return (
      <>
        <SignedIn>{children}</SignedIn>
        <SignedOut><RedirectToSignIn /></SignedOut>
      </>
    );
  } catch {
    return children;
  }
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/onboarding" element={<ProtectedRoute><Onboarding /></ProtectedRoute>} />
        <Route
          path="/"
          element={<ProtectedRoute><Layout /></ProtectedRoute>}
        >
          <Route index element={<Navigate to="/dashboard" replace />} />
          <Route path="dashboard" element={<Dashboard />} />
          <Route path="forecast" element={<Forecast />} />
          <Route path="purchase-orders" element={<PurchaseOrders />} />
          <Route path="suppliers" element={<Suppliers />} />
          <Route path="scan" element={<OCRUpload />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
