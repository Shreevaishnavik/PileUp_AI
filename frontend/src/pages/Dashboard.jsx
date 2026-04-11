import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";
import { AlertTriangle, TrendingUp, Package, DollarSign, CheckCircle, Clock, Upload } from "lucide-react";
import useStore from "../store/useStore";

const ALERT_ICONS = {
  low_stock: { icon: AlertTriangle, color: "text-amber-400", bg: "bg-amber-500/10 border-amber-500/30" },
  near_expiry: { icon: Clock, color: "text-orange-400", bg: "bg-orange-500/10 border-orange-500/30" },
  dead_stock: { icon: Package, color: "text-slate-400", bg: "bg-slate-500/10 border-slate-500/30" },
};

export default function Dashboard() {
  const { dashboardData, loadDashboard, loading, resolveAlert } = useStore();
  const navigate = useNavigate();

  useEffect(() => {
    loadDashboard();
  }, []);

  if (loading.dashboard) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="w-12 h-12 border-4 border-pileup-600 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (!dashboardData) {
    return (
      <div className="flex flex-col items-center justify-center py-16 text-center gap-5 animate-slide-in">
        <div className="w-16 h-16 rounded-2xl bg-pileup-600/20 flex items-center justify-center">
          <Package size={32} className="text-pileup-400" />
        </div>
        <div>
          <p className="text-lg font-semibold">No data yet</p>
          <p className="text-sm text-muted-foreground mt-1">Upload your sales data to see forecasts, alerts, and insights.</p>
        </div>
        <button
          onClick={() => navigate("/onboarding")}
          className="flex items-center gap-2 px-5 py-3 rounded-xl bg-pileup-600 hover:bg-pileup-700 text-white font-semibold transition-colors glow-green"
        >
          <Upload size={16} /> Get Started
        </button>
      </div>
    );
  }

  const { demand_spike_timeline, top_10_fast_movers, waste_cost_this_month, active_alerts } = dashboardData;

  const barData = [...(demand_spike_timeline || [])]
    .sort((a, b) => (b.predicted_qty || 0) - (a.predicted_qty || 0))
    .slice(0, 7)
    .map((d) => ({
      name: d.sku_name?.slice(0, 9) || "—",
      qty: Math.round(d.predicted_qty || 0),
    }));

  return (
    <div className="py-4 space-y-4 animate-slide-in">
      <h1 className="text-2xl font-bold">Dashboard</h1>

      {/* Demand Spike Timeline */}
      <div className="glass-card p-4">
        <h2 className="text-sm font-semibold text-muted-foreground mb-3 uppercase tracking-wider">7-Day Demand Forecast</h2>
        <ResponsiveContainer width="100%" height={170}>
          <BarChart data={barData} margin={{ top: 0, right: 4, left: -20, bottom: 30 }}>
            <XAxis
              dataKey="name"
              tick={{ fontSize: 9, fill: "#94a3b8" }}
              angle={-35}
              textAnchor="end"
              interval={0}
            />
            <YAxis tick={{ fontSize: 10, fill: "#94a3b8" }} />
            <Tooltip
              contentStyle={{ background: "#1e293b", border: "1px solid #334155", borderRadius: "8px", fontSize: "12px" }}
              labelStyle={{ color: "#f1f5f9" }}
              formatter={(val) => [`${val} units`, "7-day forecast"]}
            />
            <Bar dataKey="qty" fill="#22c55e" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Waste Cost */}
      <div className="glass-card p-4 flex items-center gap-3 metric-card">
        <div className="w-10 h-10 rounded-xl bg-red-500/20 flex items-center justify-center">
          <DollarSign size={20} className="text-red-400" />
        </div>
        <div>
          <p className="text-xs text-muted-foreground">Waste Cost This Month</p>
          <p className="text-xl font-bold text-red-400">₹{((waste_cost_this_month || 0) / 100).toLocaleString("en-IN")}</p>
        </div>
      </div>

      {/* Top Fast Movers */}
      <div className="glass-card p-4">
        <h2 className="text-sm font-semibold text-muted-foreground mb-3 uppercase tracking-wider flex items-center gap-2">
          <TrendingUp size={14} /> Top Fast Movers
        </h2>
        <div className="space-y-2">
          {top_10_fast_movers?.slice(0, 5).map((fm, i) => (
            <div key={fm.sku_id} className="flex items-center justify-between py-1">
              <div className="flex items-center gap-2">
                <span className="text-xs text-muted-foreground w-4">{i + 1}</span>
                <span className="text-sm font-medium">{fm.sku_name}</span>
              </div>
              <span className="text-xs text-pileup-400 font-semibold">{fm.weekly_velocity?.toFixed(1)}/wk</span>
            </div>
          ))}
        </div>
      </div>

      {/* Active Alerts */}
      {active_alerts?.length > 0 && (
        <div className="glass-card p-4">
          <h2 className="text-sm font-semibold text-muted-foreground mb-3 uppercase tracking-wider">Active Alerts</h2>
          <div className="space-y-2">
            {active_alerts.map((alert) => {
              const cfg = ALERT_ICONS[alert.type] || ALERT_ICONS.low_stock;
              const Icon = cfg.icon;
              return (
                <div key={alert.id} className={`flex items-start gap-3 p-3 rounded-xl border ${cfg.bg}`}>
                  <Icon size={16} className={`${cfg.color} mt-0.5 shrink-0`} />
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium truncate">{alert.sku_name}</p>
                    <p className="text-xs text-muted-foreground">{alert.message || alert.type.replace("_", " ")}</p>
                  </div>
                  <button
                    onClick={() => resolveAlert(alert.id)}
                    className="shrink-0 p-1 rounded-lg hover:bg-white/10 transition-colors"
                  >
                    <CheckCircle size={14} className="text-muted-foreground" />
                  </button>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
