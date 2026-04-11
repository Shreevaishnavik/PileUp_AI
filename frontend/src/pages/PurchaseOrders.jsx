import { useEffect, useState } from "react";
import { Check, ShoppingCart, ChevronDown, ChevronUp, Package } from "lucide-react";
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

  // Format rupees — unit_price is stored in ₹ (not paise)
  const fmt = (amt) =>
    `₹${Number(amt || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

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
          {purchaseOrders.map((po) => {
            const isOpen = expanded === po.id;
            const hasItems = po.line_items?.length > 0;
            return (
              <div key={po.id} className="glass-card overflow-hidden">
                {/* Header row */}
                <button
                  className="w-full p-4 flex items-center justify-between text-left"
                  onClick={() => setExpanded(isOpen ? null : po.id)}
                >
                  <div className="flex-1 min-w-0">
                    <p className="font-semibold truncate">{po.supplier_name || "Unknown Supplier"}</p>
                    <p className="text-sm text-muted-foreground mt-0.5">
                      {fmt(po.total_cost)} •{" "}
                      {new Date(po.created_at).toLocaleDateString("en-IN")} •{" "}
                      {po.line_items?.length ?? 0} item{po.line_items?.length !== 1 ? "s" : ""}
                    </p>
                  </div>
                  <div className="flex items-center gap-2 ml-2 shrink-0">
                    <span className={`text-xs font-semibold px-2 py-1 rounded-full ${STATUS_STYLES[po.status] || "status-draft"}`}>
                      {STATUS_LABELS[po.status] || po.status}
                    </span>
                    {isOpen ? <ChevronUp size={16} className="text-muted-foreground" /> : <ChevronDown size={16} className="text-muted-foreground" />}
                  </div>
                </button>

                {/* Expanded line items */}
                {isOpen && (
                  <div className="border-t border-border px-4 pb-4 animate-slide-in">
                    {hasItems ? (
                      <div className="space-y-1 mt-3">
                        {po.line_items.map((li) => {
                          const lineTotal = (li.qty ?? 0) * (li.unit_price ?? 0);
                          return (
                            <div key={li.id} className="flex justify-between text-sm py-1.5 border-b border-border/50 last:border-0">
                              <div className="flex items-center gap-2">
                                <Package size={12} className="text-muted-foreground shrink-0" />
                                <span className="text-muted-foreground">{li.sku_name || li.sku_id}</span>
                              </div>
                              <div className="text-right">
                                <span className="font-medium">
                                  × {Number(li.qty ?? 0).toFixed(1)} {li.unit || ""}
                                </span>
                                <span className="text-muted-foreground ml-2 text-xs">
                                  @ {fmt(li.unit_price)} = {fmt(lineTotal)}
                                </span>
                              </div>
                            </div>
                          );
                        })}
                        {/* Total row */}
                        <div className="flex justify-between text-sm pt-2 font-semibold">
                          <span>Total</span>
                          <span className="text-pileup-400">{fmt(po.total_cost)}</span>
                        </div>
                      </div>
                    ) : (
                      <p className="text-xs text-muted-foreground mt-3">No line item details available.</p>
                    )}

                    {po.status === "draft" && (
                      <button
                        onClick={() => confirmPO(po.id)}
                        className="mt-4 w-full py-2.5 rounded-xl bg-pileup-600 hover:bg-pileup-700 text-white font-semibold flex items-center justify-center gap-2 transition-colors"
                      >
                        <Check size={16} /> Confirm & Send WhatsApp
                      </button>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
