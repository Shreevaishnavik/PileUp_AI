import { useEffect, useState } from "react";
import { Plus, Trash2, Phone, Mail, Truck } from "lucide-react";
import useStore from "../store/useStore";
import apiClient from "../lib/apiClient";

export default function Suppliers() {
  const { suppliers, loadSuppliers } = useStore();
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ name: "", whatsapp_number: "", email: "", items_supplied: "" });
  const [saving, setSaving] = useState(false);
  const [deleteError, setDeleteError] = useState(null);

  useEffect(() => { loadSuppliers(); }, []);

  const handleSave = async () => {
    setSaving(true);
    try {
      await apiClient.post("/suppliers", {
        ...form,
        items_supplied: form.items_supplied.split(",").map((s) => s.trim()).filter(Boolean),
      });
      setForm({ name: "", whatsapp_number: "", email: "", items_supplied: "" });
      setShowForm(false);
      loadSuppliers();
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id) => {
    setDeleteError(null);
    try {
      await apiClient.delete(`/suppliers/${id}`);
      loadSuppliers();
    } catch (e) {
      const msg = e?.response?.data?.detail || e.message || "Could not delete supplier";
      setDeleteError(msg);
    }
  };

  return (
    <div className="py-4 space-y-4 animate-slide-in">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Suppliers</h1>

      {deleteError && (
        <div className="flex items-center gap-2 px-4 py-3 rounded-xl text-sm font-medium bg-red-500/20 border border-red-500/40 text-red-300">
          ⚠️ {deleteError}
          <button onClick={() => setDeleteError(null)} className="ml-auto text-red-400 hover:text-red-200">✕</button>
        </div>
      )}
        <button
          onClick={() => setShowForm(!showForm)}
          className="flex items-center gap-1 px-3 py-1.5 rounded-xl bg-pileup-600 text-white text-sm font-medium hover:bg-pileup-700 transition-colors"
        >
          <Plus size={14} /> Add
        </button>
      </div>

      {/* Add form */}
      {showForm && (
        <div className="glass-card p-4 space-y-3 animate-slide-in">
          <h2 className="font-semibold">New Supplier</h2>
          {[
            { field: "name", label: "Name", placeholder: "Ramesh Traders" },
            { field: "whatsapp_number", label: "WhatsApp", placeholder: "+91 98765 43210" },
            { field: "email", label: "Email", placeholder: "ramesh@email.com" },
            { field: "items_supplied", label: "Items (comma-separated)", placeholder: "rice, dal, oil" },
          ].map(({ field, label, placeholder }) => (
            <div key={field}>
              <label className="text-xs text-muted-foreground block mb-1">{label}</label>
              <input
                value={form[field]}
                onChange={(e) => setForm({ ...form, [field]: e.target.value })}
                placeholder={placeholder}
                className="w-full bg-secondary rounded-xl px-3 py-2 text-sm border border-border focus:border-pileup-500 focus:outline-none"
              />
            </div>
          ))}
          <div className="flex gap-2">
            <button
              onClick={() => setShowForm(false)}
              className="flex-1 py-2 rounded-xl bg-secondary text-sm font-medium hover:bg-secondary/70"
            >Cancel</button>
            <button
              onClick={handleSave}
              disabled={!form.name || saving}
              className="flex-1 py-2 rounded-xl bg-pileup-600 text-white text-sm font-medium hover:bg-pileup-700 disabled:opacity-50"
            >
              {saving ? "Saving…" : "Save"}
            </button>
          </div>
        </div>
      )}

      {/* Suppliers list */}
      <div className="space-y-3">
        {suppliers.map((s) => (
          <div key={s.id} className="glass-card p-4 flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-pileup-600/20 flex items-center justify-center shrink-0">
              <Truck size={18} className="text-pileup-400" />
            </div>
            <div className="flex-1 min-w-0">
              <p className="font-semibold truncate">{s.name}</p>
              <div className="flex items-center gap-3 mt-0.5">
                {s.whatsapp_number && (
                  <span className="text-xs text-muted-foreground flex items-center gap-1">
                    <Phone size={10} /> {s.whatsapp_number}
                  </span>
                )}
                {s.email && (
                  <span className="text-xs text-muted-foreground flex items-center gap-1 truncate">
                    <Mail size={10} /> {s.email}
                  </span>
                )}
              </div>
              {s.items_supplied?.length > 0 && (
                <p className="text-xs text-pileup-400 mt-0.5 truncate">{s.items_supplied.join(", ")}</p>
              )}
            </div>
            <button
              onClick={() => handleDelete(s.id)}
              className="p-1.5 rounded-lg hover:bg-red-500/20 text-muted-foreground hover:text-red-400 transition-colors"
            >
              <Trash2 size={14} />
            </button>
          </div>
        ))}
        {suppliers.length === 0 && (
          <p className="text-center py-10 text-muted-foreground text-sm">No suppliers yet. Add your first one above.</p>
        )}
      </div>
    </div>
  );
}

