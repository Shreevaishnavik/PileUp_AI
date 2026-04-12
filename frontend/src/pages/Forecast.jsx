import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { RefreshCw, ShoppingCart, ChevronUp, ChevronDown, CheckCircle, AlertCircle, CloudRain, Sun, Cloud } from "lucide-react";
import useStore from "../store/useStore";
import apiClient from "../lib/apiClient";

export default function Forecast() {
  const { forecasts, loading, loadForecasts, generatePO, triggerForecast, updateStock } = useStore();
  const navigate = useNavigate();
  const [sortAsc, setSortAsc] = useState(false);
  const [overrides, setOverrides] = useState({});
  const [stockOverrides, setStockOverrides] = useState({});
  const [generating, setGenerating] = useState(false);
  const [triggering, setTriggering] = useState(false);
  const [poStatus, setPoStatus] = useState(null);
  const [weather, setWeather] = useState(null); // { city, forecast: [{date, temp_max, rain_mm}] }

  useEffect(() => { loadForecasts(); }, []);

  useEffect(() => {
    apiClient.get("/weather")
      .then(res => setWeather(res.data))
      .catch(() => {});
  }, []);

  const sorted = [...forecasts].sort((a, b) =>
    sortAsc ? (a.order_qty || 0) - (b.order_qty || 0) : (b.order_qty || 0) - (a.order_qty || 0)
  );

  const confidColor = (c) =>
    c >= 0.8 ? "text-pileup-400" : c >= 0.6 ? "text-amber-400" : "text-red-400";

  const handleGeneratePO = async () => {
    setGenerating(true);
    setPoStatus(null);
    try {
      const created = await generatePO();
      if (!created || created.length === 0) {
        setPoStatus({
          type: "error",
          message: "No purchase orders created. Make sure your SKUs are linked to suppliers.",
        });
      } else {
        setPoStatus({
          type: "success",
          message: `${created.length} purchase order${created.length > 1 ? "s" : ""} created! Redirecting…`,
        });
        setTimeout(() => navigate("/purchase-orders"), 1500);
      }
    } catch (err) {
      setPoStatus({ type: "error", message: err.message });
    } finally {
      setGenerating(false);
    }
  };

  const handleTrigger = async () => {
    setTriggering(true);
    try { await triggerForecast(); } finally { setTriggering(false); }
  };

  return (
    <div className="py-4 space-y-4 animate-slide-in">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Forecast</h1>
        <button
          onClick={handleTrigger}
          disabled={triggering}
          className="flex items-center gap-1 px-3 py-1.5 rounded-xl bg-secondary text-sm hover:bg-secondary/70 transition-colors disabled:opacity-50"
        >
          <RefreshCw size={14} className={triggering ? "animate-spin" : ""} />
          {triggering ? "Running…" : "Refresh"}
        </button>
      </div>

      {/* ── Weather Strip ─────────────────────────────────────────── */}
      {weather && weather.forecast?.length > 0 && (
        <div className="glass-card p-3">
          <div className="flex items-center gap-2 mb-2">
            <Cloud size={14} className="text-pileup-400" />
            <span className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
              {weather.city} — 5-Day Weather
            </span>
          </div>
          <div className="flex gap-2 overflow-x-auto pb-1">
            {weather.forecast.map((day) => {
              const rainMm = day.rain_mm ?? 0;
              const isRainy = rainMm > 5;
              const date = new Date(day.date);
              const label = date.toLocaleDateString("en-IN", { weekday: "short", day: "numeric" });
              return (
                <div
                  key={day.date}
                  className={`flex-shrink-0 flex flex-col items-center gap-1 px-3 py-2 rounded-xl text-xs ${
                    isRainy ? "bg-blue-500/10 border border-blue-500/20" : "bg-amber-500/10 border border-amber-500/20"
                  }`}
                >
                  <span className="text-muted-foreground font-medium">{label}</span>
                  {isRainy
                    ? <CloudRain size={16} className="text-blue-400" />
                    : <Sun size={16} className="text-amber-400" />}
                  <span className="font-bold">{day.temp_max}°C</span>
                  {isRainy && (
                    <span className="text-blue-400">{rainMm}mm</span>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {loading.forecasts ? (
        <div className="flex items-center justify-center h-48">
          <div className="w-10 h-10 border-4 border-pileup-600 border-t-transparent rounded-full animate-spin" />
        </div>
      ) : (
        <>
          {sorted.length === 0 ? (
            <p className="text-center text-muted-foreground py-12">No forecasts yet. Tap Refresh to run.</p>
          ) : (
            <>
              {/* Sort header */}
              <button
                onClick={() => setSortAsc(!sortAsc)}
                className="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground transition-colors"
              >
                Sort by Order Qty {sortAsc ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
              </button>

              {/* Table */}
              <div className="glass-card overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-border text-xs text-muted-foreground">
                        <th className="text-left p-3">SKU</th>
                        <th className="text-right p-3">Stock</th>
                        <th className="text-right p-3">Pred.</th>
                        <th className="text-right p-3">Order</th>
                        <th className="text-right p-3">Conf.</th>
                      </tr>
                    </thead>
                    <tbody>
                      {sorted.map((fc) => {
                        const eff = fc.predicted_qty + (fc.claude_adjustment || 0);
                        const displayedStock = stockOverrides[fc.sku_id] ?? fc.current_stock ?? 0;
                        const orderQty = overrides[fc.sku_id] ?? fc.order_qty ?? 0;
                        return (
                          <tr key={fc.id} className="border-b border-border/50 hover:bg-white/5 transition-colors">
                            <td className="p-3">
                              <div>
                                <p className="font-medium truncate max-w-[90px]">{fc.sku_name}</p>
                                {fc.claude_reason && (
                                  <p className="text-[10px] text-pileup-400 mt-0.5 truncate max-w-[90px]">{fc.claude_reason}</p>
                                )}
                              </div>
                            </td>
                            <td className="p-3 text-right">
                              <div className="relative flex items-center justify-end">
                                <input
                                  type="number"
                                  value={displayedStock === null ? "" : displayedStock}
                                  min={0}
                                  onChange={(e) => setStockOverrides({ ...stockOverrides, [fc.sku_id]: e.target.value })}
                                  onBlur={async (e) => {
                                    const rawVal = stockOverrides[fc.sku_id];
                                    if (rawVal !== undefined && rawVal !== "") {
                                      await updateStock(fc.sku_id, Number(rawVal));
                                      // Clear local override so it relies on the mathematically perfect `fc.current_stock` derived from backend
                                      setStockOverrides(prev => {
                                          const next = {...prev};
                                          delete next[fc.sku_id];
                                          return next;
                                      });
                                    }
                                  }}
                                  className="w-16 bg-secondary rounded-lg px-2 py-1 text-right text-sm border border-border focus:border-pileup-500 focus:outline-none"
                                />
                              </div>
                            </td>
                            <td className="p-3 text-right tabular-nums">
                              <span>{eff.toFixed(0)}</span>
                              {fc.claude_adjustment !== 0 && fc.claude_adjustment !== null && (
                                <span className={`text-[10px] ml-1 ${fc.claude_adjustment > 0 ? "text-pileup-400" : "text-red-400"}`}>
                                  {fc.claude_adjustment > 0 ? "▲" : "▼"}{Math.abs(fc.claude_adjustment).toFixed(0)}
                                </span>
                              )}
                            </td>
                            <td className="p-3 text-right">
                              <input
                                type="number"
                                value={orderQty === null ? "" : orderQty}
                                min={0}
                                onChange={(e) => setOverrides({ ...overrides, [fc.sku_id]: e.target.value })}

                                className="w-14 bg-secondary rounded-lg px-2 py-1 text-right text-sm border border-border focus:border-pileup-500 focus:outline-none"
                              />
                            </td>
                            <td className={`p-3 text-right text-xs font-semibold ${confidColor(fc.confidence)}`}>
                              {(fc.confidence * 100).toFixed(0)}%
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}
        </>
      )}

      {/* Status banner */}
      {poStatus && (
        <div className={`flex items-center gap-2 px-4 py-3 rounded-xl text-sm font-medium ${
          poStatus.type === "success"
            ? "bg-pileup-600/20 border border-pileup-500/40 text-pileup-300"
            : "bg-red-500/20 border border-red-500/40 text-red-300"
        }`}>
          {poStatus.type === "success"
            ? <CheckCircle size={16} className="shrink-0" />
            : <AlertCircle size={16} className="shrink-0" />}
          {poStatus.message}
        </div>
      )}

      {/* Generate PO CTA */}
      <button
        onClick={handleGeneratePO}
        disabled={generating || sorted.length === 0}
        className="w-full py-4 rounded-2xl bg-pileup-600 hover:bg-pileup-700 text-white font-bold text-base flex items-center justify-center gap-2 glow-green transition-all disabled:opacity-50 disabled:cursor-not-allowed"
      >
        <ShoppingCart size={20} />
        {generating ? "Generating…" : "Generate Purchase Order"}
      </button>
    </div>
  );
}
