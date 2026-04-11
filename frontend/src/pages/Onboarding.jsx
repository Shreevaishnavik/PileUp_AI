import { useState, useEffect, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { useDropzone } from "react-dropzone";
import {
  Upload, Store, MapPin, Phone, Check,
  Loader2, Truck, ChevronRight, AlertCircle
} from "lucide-react";
import apiClient from "../lib/apiClient";
import useStore from "../store/useStore";

const INDIAN_CITIES = [
  "Chennai", "Mumbai", "Delhi", "Bengaluru", "Hyderabad", "Kolkata",
  "Pune", "Ahmedabad", "Jaipur", "Surat", "Lucknow", "Kanpur",
  "Nagpur", "Coimbatore", "Indore", "Thiruvananthapuram", "Bhopal",
  "Visakhapatnam", "Patna", "Vadodara",
];

const STEPS = ["Shop Details", "Suppliers", "Sales Data"];

export default function Onboarding() {
  const navigate = useNavigate();
  const { setShop } = useStore();
  const [step, setStep] = useState(0);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  // Fresh shop data fetched from server
  const [shopData, setShopData] = useState(null);
  const [shopLoading, setShopLoading] = useState(true);

  // Shop form
  const [shopForm, setShopForm] = useState({
    name: "",
    city: "Chennai",
    owner_phone: "",
  });

  // Seeded suppliers (loaded from API)
  const [seededSuppliers, setSeededSuppliers] = useState([]);
  const [suppliersLoading, setSuppliersLoading] = useState(false);

  // CSV upload
  const [csvFile, setCsvFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState(null);

  // ── Fetch fresh shop + suppliers from server on mount ─────────────────
  useEffect(() => {
    (async () => {
      setShopLoading(true);
      try {
        const { data } = await apiClient.get("/shops/me");
        setShopData(data);
        setShop(data); // keep store in sync
        setShopForm({
          name: data.name === "My Shop" ? "" : (data.name || ""),
          city: data.city || "Chennai",
          owner_phone: data.owner_phone || "",
        });
      } catch (e) {
        setError("Could not load shop info. Please login again.");
      } finally {
        setShopLoading(false);
      }
    })();
  }, []);

  // ── Load suppliers when moving to step 1 ──────────────────────────────
  useEffect(() => {
    if (step === 1) {
      setSuppliersLoading(true);
      apiClient.get("/suppliers")
        .then(({ data }) => setSeededSuppliers(data))
        .catch(() => {})
        .finally(() => setSuppliersLoading(false));
    }
  }, [step]);

  // ── CSV dropzone ───────────────────────────────────────────────────────
  const onDrop = useCallback((files) => {
    if (files[0]) { setCsvFile(files[0]); setUploadResult(null); }
  }, []);
  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { "text/csv": [".csv"] },
    maxFiles: 1,
  });

  // ── Step 1: Save shop details ──────────────────────────────────────────
  const handleShopNext = async () => {
    if (!shopForm.name.trim()) {
      setError("Please enter your shop name.");
      return;
    }
    setError(null);
    setSaving(true);
    try {
      // Use fresh shopData.id (not stale persisted store)
      const id = shopData?.id;
      if (id) {
        const { data } = await apiClient.patch(`/shops/${id}`, {
          name: shopForm.name.trim(),
          city: shopForm.city,
          owner_phone: shopForm.owner_phone.trim() || null,
        });
        setShopData(data);
        setShop(data);
      }
      setStep(1);
    } catch (e) {
      setError(e?.response?.data?.detail || "Error saving shop details. Please try again.");
    } finally {
      setSaving(false);
    }
  };

  // ── Step 3: Upload CSV ─────────────────────────────────────────────────
  const handleCSVUpload = async () => {
    if (!csvFile) return;
    setUploading(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append("file", csvFile);
      const { data } = await apiClient.post("/sales/upload", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setUploadResult(data);
    } catch (e) {
      setError(e?.response?.data?.detail || "Upload failed. Please try again.");
    } finally {
      setUploading(false);
    }
  };

  // ── Loading state ──────────────────────────────────────────────────────
  if (shopLoading) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center">
        <Loader2 size={36} className="animate-spin text-pileup-400" />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background px-4 py-8 max-w-sm mx-auto">
      {/* Header */}
      <div className="text-center mb-8 animate-slide-in">
        <div className="w-14 h-14 rounded-2xl bg-pileup-600 flex items-center justify-center mx-auto mb-3 glow-green text-2xl">
          🛒
        </div>
        <h1 className="text-2xl font-bold text-gradient">Set up your shop</h1>
        <p className="text-muted-foreground text-sm mt-1">Just 3 quick steps</p>
      </div>

      {/* Step indicator */}
      <div className="flex items-center gap-2 mb-8">
        {STEPS.map((s, i) => (
          <div key={s} className="flex-1">
            <div
              className={`h-1.5 rounded-full transition-all ${
                i <= step ? "bg-pileup-500" : "bg-secondary"
              }`}
            />
            <p
              className={`text-[10px] mt-1 text-center ${
                i === step ? "text-pileup-400 font-semibold" : "text-muted-foreground"
              }`}
            >
              {s}
            </p>
          </div>
        ))}
      </div>

      {/* Error banner */}
      {error && (
        <div className="glass-card p-3 mb-4 border border-red-500/30 flex items-start gap-2 animate-slide-in">
          <AlertCircle size={16} className="text-red-400 mt-0.5 shrink-0" />
          <p className="text-sm text-red-400">{error}</p>
        </div>
      )}

      {/* ═══ Step 1: Shop Details ═══ */}
      {step === 0 && (
        <div className="glass-card p-5 space-y-4 animate-slide-in">
          <div>
            <label className="text-xs text-muted-foreground block mb-1.5 font-medium">
              Shop Name *
            </label>
            <div className="relative">
              <Store size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
              <input
                value={shopForm.name}
                onChange={(e) => { setShopForm({ ...shopForm, name: e.target.value }); setError(null); }}
                placeholder="e.g. Lakshmi Kirana Store"
                className="w-full bg-secondary rounded-xl pl-10 pr-4 py-2.5 text-sm border border-border focus:border-pileup-500 focus:outline-none"
                autoFocus
              />
            </div>
          </div>

          <div>
            <label className="text-xs text-muted-foreground block mb-1.5 font-medium">
              City / Location
            </label>
            <div className="relative">
              <MapPin size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
              <select
                value={shopForm.city}
                onChange={(e) => setShopForm({ ...shopForm, city: e.target.value })}
                className="w-full bg-secondary rounded-xl pl-10 pr-4 py-2.5 text-sm border border-border focus:border-pileup-500 focus:outline-none appearance-none cursor-pointer"
              >
                {INDIAN_CITIES.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="text-xs text-muted-foreground block mb-1.5 font-medium">
              WhatsApp Number
            </label>
            <div className="relative">
              <Phone size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
              <input
                type="tel"
                value={shopForm.owner_phone}
                onChange={(e) => setShopForm({ ...shopForm, owner_phone: e.target.value })}
                placeholder="+91 98765 43210"
                className="w-full bg-secondary rounded-xl pl-10 pr-4 py-2.5 text-sm border border-border focus:border-pileup-500 focus:outline-none"
              />
            </div>
          </div>

          <button
            onClick={handleShopNext}
            disabled={!shopForm.name.trim() || saving}
            className="w-full py-3 rounded-xl bg-pileup-600 hover:bg-pileup-700 text-white font-semibold disabled:opacity-50 transition-colors flex items-center justify-center gap-2"
          >
            {saving ? (
              <><Loader2 size={16} className="animate-spin" /> Saving…</>
            ) : (
              <>Next <ChevronRight size={16} /></>
            )}
          </button>
        </div>
      )}

      {/* ═══ Step 2: Suppliers (pre-seeded, read-only) ═══ */}
      {step === 1 && (
        <div className="glass-card p-5 space-y-4 animate-slide-in">
          <div className="flex items-center gap-2 mb-1">
            <Truck size={16} className="text-pileup-400" />
            <p className="text-sm font-semibold">Your Suppliers</p>
          </div>
          <p className="text-xs text-muted-foreground">
            These suppliers are pre-configured based on common kirana items. You can edit them anytime from the Suppliers tab.
          </p>

          {suppliersLoading ? (
            <div className="flex justify-center py-4">
              <Loader2 size={24} className="animate-spin text-pileup-400" />
            </div>
          ) : (
            <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
              {seededSuppliers.map((sup) => (
                <div key={sup.id} className="bg-secondary rounded-xl px-3 py-2.5">
                  <p className="text-sm font-medium">{sup.name}</p>
                  <p className="text-xs text-muted-foreground mt-0.5">
                    {sup.items_supplied?.join(", ")} • {sup.lead_time_days}d lead
                  </p>
                </div>
              ))}
              {seededSuppliers.length === 0 && (
                <p className="text-sm text-muted-foreground text-center py-4">No suppliers yet.</p>
              )}
            </div>
          )}

          <button
            onClick={() => setStep(2)}
            className="w-full py-3 rounded-xl bg-pileup-600 hover:bg-pileup-700 text-white font-semibold transition-colors flex items-center justify-center gap-2"
          >
            Next <ChevronRight size={16} />
          </button>
        </div>
      )}

      {/* ═══ Step 3: Sales Data (Optional CSV) ═══ */}
      {step === 2 && (
        <div className="space-y-4 animate-slide-in">
          <div className="glass-card p-5 space-y-4">
            <div className="text-center mb-2">
              <p className="text-sm font-semibold">Upload Sales CSV</p>
              <p className="text-xs text-muted-foreground mt-1">
                Optional — upload your historical sales data to get better forecasts.
                You can also do this later from the Upload tab.
              </p>
            </div>

            <div
              {...getRootProps()}
              className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all ${
                isDragActive
                  ? "border-pileup-500 bg-pileup-500/10"
                  : "border-border hover:border-pileup-500/50"
              }`}
            >
              <input {...getInputProps()} />
              <Upload size={28} className="mx-auto mb-2 text-muted-foreground" />
              {csvFile ? (
                <p className="text-sm text-pileup-400 font-medium">{csvFile.name}</p>
              ) : (
                <p className="text-sm text-muted-foreground">Drop CSV or tap to browse</p>
              )}
              <p className="text-xs text-muted-foreground mt-1">
                Columns: sku_name, qty_sold, sale_date
              </p>
            </div>

            {uploadResult && (
              <div className="text-sm space-y-1">
                <p className="text-pileup-400">✓ {uploadResult.inserted} rows imported</p>
                {uploadResult.errors?.length > 0 && (
                  <p className="text-amber-400">{uploadResult.errors.length} rows skipped</p>
                )}
              </div>
            )}

            {csvFile && !uploadResult && (
              <button
                onClick={handleCSVUpload}
                disabled={uploading}
                className="w-full py-2.5 rounded-xl bg-pileup-600 text-white text-sm font-semibold disabled:opacity-50 flex items-center justify-center gap-2"
              >
                {uploading ? <><Loader2 size={14} className="animate-spin" /> Uploading…</> : "Upload CSV"}
              </button>
            )}
          </div>

          <button
            onClick={() => navigate("/dashboard")}
            className="w-full py-3 rounded-xl bg-pileup-600 hover:bg-pileup-700 text-white font-bold flex items-center justify-center gap-2 glow-green transition-all"
          >
            <Check size={18} /> {uploadResult ? "Go to Dashboard" : "Skip & Go to Dashboard"}
          </button>
        </div>
      )}
    </div>
  );
}
