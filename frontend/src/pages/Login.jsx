import { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  User, Lock, ChevronRight, Loader2, ArrowRight, ShoppingBag, Eye, EyeOff
} from "lucide-react";
import apiClient from "../lib/apiClient";
import useStore from "../store/useStore";

export default function Login() {
  const [mode, setMode] = useState("welcome"); // welcome | login | register
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [showPwd, setShowPwd] = useState(false);
  const navigate = useNavigate();
  const setShop = useStore((s) => s.setShop);

  const [form, setForm] = useState({ username: "", password: "" });

  const updateForm = (field, value) => {
    setForm((prev) => ({ ...prev, [field]: value }));
    setError(null);
  };

  // ── Login ──
  const handleLogin = async () => {
    if (!form.username.trim()) { setError("Enter your username"); return; }
    if (!form.password) { setError("Enter your password"); return; }

    setLoading(true);
    setError(null);
    try {
      const { data } = await apiClient.post("/auth/login", {
        username: form.username.trim().toLowerCase(),
        password: form.password,
      });
      localStorage.setItem("pileup_username", data.username);
      setShop(data);
      navigate("/dashboard");
    } catch (e) {
      setError(e?.response?.data?.detail || "Login failed");
    } finally {
      setLoading(false);
    }
  };

  // ── Register ──
  const handleRegister = async () => {
    if (!form.username.trim() || form.username.trim().length < 3) {
      setError("Username must be at least 3 characters");
      return;
    }
    if (!form.password || form.password.length < 4) {
      setError("Password must be at least 4 characters");
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const { data } = await apiClient.post("/auth/register", {
        username: form.username.trim().toLowerCase(),
        password: form.password,
      });
      localStorage.setItem("pileup_username", data.username);
      setShop(data);
      navigate("/onboarding");
    } catch (e) {
      setError(e?.response?.data?.detail || "Registration failed");
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter") {
      mode === "login" ? handleLogin() : handleRegister();
    }
  };

  return (
    <div className="min-h-screen bg-background flex items-center justify-center px-4">
      <div className="w-full max-w-sm">
        {/* Header */}
        <div className="text-center mb-8 animate-slide-in">
          <div className="w-20 h-20 rounded-3xl bg-gradient-to-br from-pileup-500 to-pileup-700 flex items-center justify-center mx-auto mb-4 glow-green shadow-2xl">
            <span className="text-4xl">🛒</span>
          </div>
          <h1 className="text-3xl font-bold text-gradient">PileUp AI</h1>
          <p className="text-muted-foreground mt-1 text-sm">
            Smart inventory for your shop
          </p>
        </div>

        {/* Error Banner */}
        {error && (
          <div className="glass-card p-3 mb-4 border border-red-500/30">
            <p className="text-sm text-red-400 text-center">{error}</p>
          </div>
        )}

        {/* ═══ WELCOME ═══ */}
        {mode === "welcome" && (
          <div className="space-y-3 animate-slide-in">
            <div className="glass-card p-6 space-y-4">
              <div className="text-center space-y-2">
                <ShoppingBag size={28} className="text-pileup-400 mx-auto" />
                <p className="text-sm text-muted-foreground">
                  AI-powered demand forecasting & automated purchase orders for kirana stores
                </p>
              </div>
              <button
                onClick={() => setMode("login")}
                className="w-full py-3.5 rounded-2xl bg-pileup-600 hover:bg-pileup-700 text-white font-semibold text-base flex items-center justify-center gap-2 glow-green transition-all"
              >
                Login <ArrowRight size={16} />
              </button>
              <button
                onClick={() => setMode("register")}
                className="w-full py-3 rounded-2xl bg-secondary hover:bg-secondary/80 text-foreground font-semibold text-sm flex items-center justify-center gap-2 transition-all"
              >
                New here? Register
              </button>
            </div>
          </div>
        )}

        {/* ═══ LOGIN ═══ */}
        {mode === "login" && (
          <div className="glass-card p-6 space-y-4 animate-slide-in" onKeyDown={handleKeyDown}>
            <div className="text-center">
              <h2 className="font-bold text-lg">Welcome back!</h2>
              <p className="text-xs text-muted-foreground mt-1">Enter your credentials</p>
            </div>

            <div>
              <label className="text-xs text-muted-foreground block mb-1.5 font-medium">Username</label>
              <div className="relative">
                <User size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
                <input
                  value={form.username}
                  onChange={(e) => updateForm("username", e.target.value)}
                  placeholder="yourname"
                  className="w-full bg-secondary rounded-xl pl-10 pr-4 py-3 text-sm border border-border focus:border-pileup-500 focus:outline-none focus:ring-1 focus:ring-pileup-500/30"
                  autoFocus
                />
              </div>
            </div>

            <div>
              <label className="text-xs text-muted-foreground block mb-1.5 font-medium">Password</label>
              <div className="relative">
                <Lock size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
                <input
                  type={showPwd ? "text" : "password"}
                  value={form.password}
                  onChange={(e) => updateForm("password", e.target.value)}
                  placeholder="••••••"
                  className="w-full bg-secondary rounded-xl pl-10 pr-10 py-3 text-sm border border-border focus:border-pileup-500 focus:outline-none focus:ring-1 focus:ring-pileup-500/30"
                />
                <button
                  type="button"
                  onClick={() => setShowPwd(!showPwd)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                >
                  {showPwd ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            <button
              onClick={handleLogin}
              disabled={loading}
              className="w-full py-3.5 rounded-2xl bg-pileup-600 hover:bg-pileup-700 text-white font-bold text-base flex items-center justify-center gap-2 glow-green transition-all disabled:opacity-50"
            >
              {loading ? <Loader2 size={18} className="animate-spin" /> : <>Login <ChevronRight size={16} /></>}
            </button>

            <button
              onClick={() => { setMode("register"); setError(null); setForm({ username: "", password: "" }); }}
              className="w-full text-center text-xs text-muted-foreground hover:text-pileup-400 transition-colors"
            >
              Don't have an account? <span className="font-semibold text-pileup-400">Register</span>
            </button>
          </div>
        )}

        {/* ═══ REGISTER ═══ */}
        {mode === "register" && (
          <div className="glass-card p-6 space-y-4 animate-slide-in" onKeyDown={handleKeyDown}>
            <div className="text-center">
              <h2 className="font-bold text-lg">Create your account</h2>
              <p className="text-xs text-muted-foreground mt-1">Choose a username and password</p>
            </div>

            <div>
              <label className="text-xs text-muted-foreground block mb-1.5 font-medium">Username</label>
              <div className="relative">
                <User size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
                <input
                  value={form.username}
                  onChange={(e) => updateForm("username", e.target.value)}
                  placeholder="Choose a username"
                  className="w-full bg-secondary rounded-xl pl-10 pr-4 py-3 text-sm border border-border focus:border-pileup-500 focus:outline-none focus:ring-1 focus:ring-pileup-500/30"
                  autoFocus
                />
              </div>
            </div>

            <div>
              <label className="text-xs text-muted-foreground block mb-1.5 font-medium">Password</label>
              <div className="relative">
                <Lock size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
                <input
                  type={showPwd ? "text" : "password"}
                  value={form.password}
                  onChange={(e) => updateForm("password", e.target.value)}
                  placeholder="Set a password (min 4 chars)"
                  className="w-full bg-secondary rounded-xl pl-10 pr-10 py-3 text-sm border border-border focus:border-pileup-500 focus:outline-none focus:ring-1 focus:ring-pileup-500/30"
                />
                <button
                  type="button"
                  onClick={() => setShowPwd(!showPwd)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                >
                  {showPwd ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            <button
              onClick={handleRegister}
              disabled={loading}
              className="w-full py-3.5 rounded-2xl bg-pileup-600 hover:bg-pileup-700 text-white font-bold text-base flex items-center justify-center gap-2 glow-green transition-all disabled:opacity-50"
            >
              {loading ? <Loader2 size={18} className="animate-spin" /> : <>Register <ChevronRight size={16} /></>}
            </button>

            <button
              onClick={() => { setMode("login"); setError(null); setForm({ username: "", password: "" }); }}
              className="w-full text-center text-xs text-muted-foreground hover:text-pileup-400 transition-colors"
            >
              Already have an account? <span className="font-semibold text-pileup-400">Login</span>
            </button>
          </div>
        )}

        <p className="text-center text-xs text-muted-foreground mt-6">
          PileUp AI • Built for Bharat 🇮🇳
        </p>
      </div>
    </div>
  );
}
