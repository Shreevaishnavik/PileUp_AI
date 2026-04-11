import { useEffect } from "react";
import { Outlet, NavLink, useNavigate } from "react-router-dom";
import {
  LayoutDashboard, TrendingUp, ShoppingCart,
  Truck, Upload, Settings, LogOut
} from "lucide-react";
import useStore from "../store/useStore";

const NAV = [
  { to: "/dashboard", icon: LayoutDashboard, label: "Home" },
  { to: "/forecast", icon: TrendingUp, label: "Forecast" },
  { to: "/scan", icon: Upload, label: "Upload" },
  { to: "/purchase-orders", icon: ShoppingCart, label: "Orders" },
  { to: "/suppliers", icon: Truck, label: "Suppliers" },
];

export default function Layout() {
  const { loadDashboard, loadShop, setShop } = useStore();
  const navigate = useNavigate();

  const handleLogout = () => {
    setShop(null);
    localStorage.removeItem("pileup_username");
    navigate("/login");
  };

  useEffect(() => {
    loadShop().then(() => loadDashboard());
  }, []);

  return (
    <div className="min-h-screen bg-background flex flex-col max-w-md mx-auto">
      {/* Top bar */}
      <header className="flex items-center justify-between px-4 pt-4 pb-2 sticky top-0 z-50 bg-background/95 backdrop-blur">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-xl bg-pileup-600 flex items-center justify-center text-sm">🛒</div>
          <span className="font-bold text-lg text-gradient">PileUp AI</span>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => navigate("/onboarding")}
            className="p-2 rounded-xl bg-secondary hover:bg-secondary/80 transition-colors"
            title="Setup & Upload Data"
          >
            <Settings size={18} />
          </button>
          <button
            onClick={handleLogout}
            className="p-2 rounded-xl bg-secondary hover:bg-red-500/20 hover:text-red-400 transition-colors"
            title="Logout"
          >
            <LogOut size={18} />
          </button>
        </div>
      </header>

      {/* Page content */}
      <main className="flex-1 overflow-y-auto px-4 pb-24">
        <Outlet />
      </main>

      {/* Bottom navigation */}
      <nav className="fixed bottom-0 left-1/2 -translate-x-1/2 w-full max-w-md bg-background/95 backdrop-blur border-t border-border bottom-nav z-50">
        <div className="flex items-center justify-around py-2">
          {NAV.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex flex-col items-center gap-0.5 px-3 py-1.5 rounded-xl transition-all ${
                  isActive
                    ? "text-pileup-400 bg-pileup-600/20"
                    : "text-muted-foreground hover:text-foreground"
                }`
              }
            >
              <Icon size={20} />
              <span className="text-[10px] font-medium">{label}</span>
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  );
}
