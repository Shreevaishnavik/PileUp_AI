import { create } from "zustand";
import { devtools, persist } from "zustand/middleware";
import apiClient from "../lib/apiClient";

const useStore = create(
  devtools(
    persist(
      (set, get) => ({
        // ── State ──────────────────────────────────────────────────────────
        shop: null,
        skus: [],
        forecasts: [],
        purchaseOrders: [],
        alerts: [],
        suppliers: [],
        dashboardData: null,
        loading: {},
        errors: {},

        // ── Internal helpers ───────────────────────────────────────────────
        _setLoading: (key, val) =>
          set((s) => ({ loading: { ...s.loading, [key]: val } })),
        _setError: (key, val) =>
          set((s) => ({ errors: { ...s.errors, [key]: val } })),

        // ── Shop ───────────────────────────────────────────────────────────
        setShop: (shop) => set({ shop }),

        loadShop: async () => {
          try {
            const { data } = await apiClient.get("/shops/me");
            set({ shop: data });
          } catch (e) {
            // ignore in dev — shop may already be set
          }
        },

        // ── Dashboard ──────────────────────────────────────────────────────
        loadDashboard: async () => {
          const shopId = get().shop?.id;
          if (!shopId) return;
          get()._setLoading("dashboard", true);
          try {
            const { data } = await apiClient.get(`/shops/${shopId}/dashboard`);
            set({ dashboardData: data, alerts: data.active_alerts || [] });
          } catch (e) {
            get()._setError("dashboard", e.message);
          } finally {
            get()._setLoading("dashboard", false);
          }
        },

        // ── SKUs ───────────────────────────────────────────────────────────
        loadSKUs: async () => {
          get()._setLoading("skus", true);
          try {
            const { data } = await apiClient.get("/skus");
            set({ skus: data });
          } catch (e) {
            get()._setError("skus", e.message);
          } finally {
            get()._setLoading("skus", false);
          }
        },

        updateStock: async (skuId, current_stock) => {
          const { data } = await apiClient.patch(`/skus/${skuId}/stock`, { current_stock });
          set((s) => {
            const newForecasts = s.forecasts.map((fc) => {
              if (fc.sku_id === skuId) {
                const eff = fc.predicted_qty + (fc.claude_adjustment || 0);
                const newOrderQty = Math.max(0, eff - current_stock);
                return { ...fc, current_stock, order_qty: newOrderQty };
              }
              return fc;
            });
            return {
              skus: s.skus.map((sk) => (sk.id === skuId ? data : sk)),
              forecasts: newForecasts,
            };
          });
        },

        // ── Suppliers ──────────────────────────────────────────────────────
        loadSuppliers: async () => {
          get()._setLoading("suppliers", true);
          try {
            const { data } = await apiClient.get("/suppliers");
            set({ suppliers: data });
          } catch (e) {
            get()._setError("suppliers", e.message);
          } finally {
            get()._setLoading("suppliers", false);
          }
        },

        addSupplier: async (payload) => {
          const { data } = await apiClient.post("/suppliers", payload);
          set((s) => ({ suppliers: [...s.suppliers, data] }));
          return data;
        },

        // ── Forecasts ──────────────────────────────────────────────────────
        loadForecasts: async () => {
          const shopId = get().shop?.id;
          if (!shopId) return;
          get()._setLoading("forecasts", true);
          try {
            const { data } = await apiClient.get(`/forecasts/${shopId}/latest`);
            set({ forecasts: data });
          } catch (e) {
            get()._setError("forecasts", e.message);
          } finally {
            get()._setLoading("forecasts", false);
          }
        },

        triggerForecast: async () => {
          const shopId = get().shop?.id;
          const { data } = await apiClient.post(`/forecasts/${shopId}/trigger`);
          return data;
        },

        // ── Purchase Orders ────────────────────────────────────────────────
        loadPurchaseOrders: async () => {
          get()._setLoading("pos", true);
          try {
            const { data } = await apiClient.get("/purchase-orders");
            set({ purchaseOrders: data });
          } catch (e) {
            get()._setError("pos", e.message);
          } finally {
            get()._setLoading("pos", false);
          }
        },

        generatePO: async () => {
          try {
            // Use 60s timeout — endpoint does DB work for all suppliers
            const { data } = await apiClient.post("/purchase-orders/generate", null, { timeout: 60000 });
            set((s) => ({ purchaseOrders: [...data, ...s.purchaseOrders] }));
            return data;
          } catch (e) {
            const msg = e?.response?.data?.detail || e.message || "Failed to generate purchase orders";
            throw new Error(msg);
          }
        },

        confirmPO: async (poId) => {
          await apiClient.post(`/purchase-orders/${poId}/confirm`);
          // Show 'confirmed' immediately
          set((s) => ({
            purchaseOrders: s.purchaseOrders.map((po) =>
              po.id === poId ? { ...po, status: "confirmed" } : po
            ),
          }));
          // After 3 seconds, reload to pick up 'sent' status from background task
          setTimeout(async () => {
            try {
              const { data } = await apiClient.get("/purchase-orders");
              set({ purchaseOrders: data });
            } catch (_) {}
          }, 3000);
        },

        // ── Alerts ─────────────────────────────────────────────────────────
        loadAlerts: async () => {
          const { data } = await apiClient.get("/alerts");
          set({ alerts: data });
        },

        resolveAlert: async (alertId) => {
          await apiClient.post(`/alerts/${alertId}/resolve`);
          set((s) => ({
            alerts: s.alerts.filter((a) => a.id !== alertId),
          }));
        },
      }),
      {
        name: "pileup-store",
        version: 2,  // bumped to clear stale shop ID from persisted state
        partialize: (state) => ({ shop: state.shop }),
      }
    ),
    { name: "PileUp AI" }
  )
);

export default useStore;
