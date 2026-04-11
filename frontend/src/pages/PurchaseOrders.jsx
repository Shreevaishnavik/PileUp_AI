import { useEffect, useState } from "react";
import { Check, Send, X, ShoppingCart } from "lucide-react";
import useStore from "../store/useStore";

const STATUS_LABELS = {
  draft: "Draft",
  preview_sent: "Preview Sent",
  confirmed: "Confirmed",
  sent: "Sent",
  cancelled: "Cancelled",
};

const STATUS_STYLES = {
  draft: "status-draft",
  preview_sent: "status-preview_sent",
  confirmed: "status-confirmed",
  sent: "status-sent",
  cancelled: "status-cancelled",
};

export default function PurchaseOrders() {
  const { purchaseOrders, loading, loadPurchaseOrders, confirmPO } = useStore();
  const [expanded, setExpanded] = useState(null);

  useEffect(() => { loadPurchaseOrders(); }, []);

  return (
    <div className="py-4 space-y-4 animate-slide-in">
      <h1 className="text-2xl font-bold">Purchase Orders</h1>

      {loading.pos ? (
        <div className="flex items-center justify-center h-48">
          <div className="w-10 h-10 border-4 border-pileup-600 border-t-transparent rounded-full animate-spin" />
        </div>
      ) : purchaseOrders.length === 0 ? (
        <div className="text-center py-16 text-muted-foreground">
          <ShoppingCart size={40} className="mx-auto mb-3 opacity-30" />
          <p>No purchase orders yet.</p>
          <p className="text-xs mt-1">Generate one from the Forecast tab.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {purchaseOrders.map((po) => (
            <div
              key={po.id}
              className="glass-card overflow-hidden"
            >
              <button
                className="w-full p-4 flex items-center justify-between text-left"
                onClick={() => setExpanded(expanded === po.id ? null : po.id)}
              >
                <div>
                  <p className="font-semibold">{po.supplier_name || "Unknown Supplier"}</p>
                  <p className="text-sm text-muted-foreground">
                    ₹{(po.total_cost / 100).toLocaleString("en-IN")} •{" "}
                    {new Date(po.created_at).toLocaleDateString("en-IN")}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <span className={`text-xs font-semibold px-2 py-1 rounded-full ${STATUS_STYLES[po.status] || "status-draft"}`}>
                    {STATUS_LABELS[po.status] || po.status}
                  </span>
                </div>
              </button>

              {/* Expanded line items */}
              {expanded === po.id && (
                <div className="border-t border-border px-4 pb-4 animate-slide-in">
                  <div className="space-y-1 mt-3">
                    {po.line_items?.map((li) => (
                      <div key={li.id} className="flex justify-between text-sm py-1">
                        <span className="text-muted-foreground">{li.sku_name || li.sku_id}</span>
                        <span className="font-medium">
                          × {li.qty?.toFixed(0)} — ₹{((li.qty * li.unit_price) / 100).toFixed(2)}
                        </span>
                      </div>
                    ))}
                  </div>

                  {po.status === "draft" && (
                    <button
                      onClick={() => confirmPO(po.id)}
                      className="mt-4 w-full py-2.5 rounded-xl bg-pileup-600 hover:bg-pileup-700 text-white font-semibold flex items-center justify-center gap-2 transition-colors"
                    >
                      <Check size={16} /> Confirm & Send
                    </button>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
