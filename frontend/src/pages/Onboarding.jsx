import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useDropzone } from "react-dropzone";
import { Upload, Link, MessageCircle, Check } from "lucide-react";
import apiClient from "../lib/apiClient";
import useStore from "../store/useStore";

const INDIAN_CITIES = [
  "Mumbai", "Delhi", "Bengaluru", "Chennai", "Hyderabad", "Kolkata",
  "Pune", "Ahmedabad", "Jaipur", "Surat", "Lucknow", "Kanpur",
  "Nagpur", "Coimbatore", "Indore", "Thiruvananthapuram", "Bhopal",
  "Visakhapatnam", "Patna", "Vadodara",
];

const STEPS = ["Shop Details", "Suppliers", "Sales Data"];

export default function Onboarding() {
  const navigate = useNavigate();
  const { setShop, addSupplier } = useStore();
  const [step, setStep] = useState(0);
  const [shopForm, setShopForm] = useState({ name: "", city: "Chennai", owner_phone: "", language: "en" });
  const [suppliers, setSuppliers] = useState([{ name: "", whatsapp_number: "", items_supplied: "" }]);
  const [salesTab, setSalesTab] = useState("csv");
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState(null);
  const [syncing, setSyncing] = useState(false);
  const [posKey, setPosKey] = useState("");
  const [shopCreated, setShopCreated] = useState(null);

  const { getRootProps, getInputProps, isDragActive, acceptedFiles } = useDropzone({
    accept: { "text/csv": [".csv"] },
    maxFiles: 1,
  });

  const handleShopNext = async () => {
    if (!shopForm.name.trim() || !shopForm.owner_phone.trim()) {
      alert("Please enter your shop name and WhatsApp number.");
      return;
    }
    try {
      const { data } = await apiClient.post("/shops", shopForm);
      setShopCreated(data);
      setShop(data);
      setStep(1);
    } catch (e) {
      if (e.response?.status === 409) {
        // Shop already exists — fetch it and continue setup
        try {
          const { data } = await apiClient.get("/shops/me");
          setShopCreated(data);
          setShop(data);
          setStep(1);
        } catch {
          // Fallback: just advance with what we have
          setStep(1);
        }
      } else {
        alert(e.response?.data?.detail || "Error creating shop. Please try again.");
      }
    }
  };

  const handleSuppliersNext = async () => {
    for (const sup of suppliers) {
      if (sup.name.trim()) {
        await addSupplier({
          ...sup,
          items_supplied: sup.items_supplied.split(",").map((s) => s.trim()).filter(Boolean),
        }).catch(() => {});
      }
    }
    setStep(2);
  };

  const handleCSVUpload = async () => {
    if (!acceptedFiles[0] || !shopCreated) return;
    setUploading(true);
    const fd = new FormData();
    fd.append("file", acceptedFiles[0]);
    try {
      const { data } = await apiClient.post("/sales/upload", fd, { headers: { "Content-Type": "multipart/form-data" } });
      setUploadResult(data);
    } finally {
      setUploading(false);
    }
  };

  const handlePosSync = async () => {
    setSyncing(true);
    try {
      await apiClient.post("/sales/pos-sync");
    } finally {
      setSyncing(false);
    }
  };

  return (
    <div className="min-h-screen bg-background px-4 py-8 max-w-sm mx-auto">
      {/* Header */}
      <div className="text-center mb-8">
        <div className="w-14 h-14 rounded-2xl bg-pileup-600 flex items-center justify-center mx-auto mb-3 glow-green text-2xl">🛒</div>
        <h1 className="text-2xl font-bold text-gradient">Set up PileUp AI</h1>
        <p className="text-muted-foreground text-sm mt-1">Just 3 quick steps</p>
      </div>

      {/* Step indicator */}
      <div className="flex items-center gap-2 mb-8">
        {STEPS.map((s, i) => (
          <div key={s} className="flex-1">
            <div className={`h-1.5 rounded-full transition-all ${i <= step ? "bg-pileup-500" : "bg-secondary"}`} />
            <p className={`text-[10px] mt-1 text-center ${i === step ? "text-pileup-400 font-semibold" : "text-muted-foreground"}`}>{s}</p>
          </div>
        ))}
      </div>

      {/* Step 1: Shop details */}
      {step === 0 && (
        <div className="glass-card p-5 space-y-4 animate-slide-in">
          {[
            { field: "name", label: "Shop Name", placeholder: "Lakshmi Kirana Store" },
            { field: "owner_phone", label: "WhatsApp Number", placeholder: "+91 98765 43210" },
          ].map(({ field, label, placeholder }) => (
            <div key={field}>
              <label className="text-xs text-muted-foreground block mb-1">{label}</label>
              <input
                value={shopForm[field]}
                onChange={(e) => setShopForm({ ...shopForm, [field]: e.target.value })}
                placeholder={placeholder}
                className="w-full bg-secondary rounded-xl px-3 py-2.5 text-sm border border-border focus:border-pileup-500 focus:outline-none"
              />
            </div>
          ))}
          <div>
            <label className="text-xs text-muted-foreground block mb-1">City</label>
            <select
              value={shopForm.city}
              onChange={(e) => setShopForm({ ...shopForm, city: e.target.value })}
              className="w-full bg-secondary rounded-xl px-3 py-2.5 text-sm border border-border focus:border-pileup-500 focus:outline-none"
            >
              {INDIAN_CITIES.map((c) => <option key={c}>{c}</option>)}
            </select>
          </div>
          <button
            onClick={handleShopNext}
            disabled={!shopForm.name || !shopForm.owner_phone}
            className="w-full py-3 rounded-xl bg-pileup-600 hover:bg-pileup-700 text-white font-semibold disabled:opacity-50 transition-colors"
          >
            Next →
          </button>
        </div>
      )}

      {/* Step 2: Suppliers */}
      {step === 1 && (
        <div className="glass-card p-5 space-y-4 animate-slide-in">
          {suppliers.map((sup, i) => (
            <div key={i} className="space-y-2 pb-3 border-b border-border">
              {["name", "whatsapp_number", "items_supplied"].map((field) => (
                <input
                  key={field}
                  value={sup[field]}
                  onChange={(e) => {
                    const upd = [...suppliers];
                    upd[i] = { ...upd[i], [field]: e.target.value };
                    setSuppliers(upd);
                  }}
                  placeholder={{ name: "Supplier name", whatsapp_number: "WhatsApp", items_supplied: "Items (comma sep.)" }[field]}
                  className="w-full bg-secondary rounded-xl px-3 py-2 text-sm border border-border focus:border-pileup-500 focus:outline-none"
                />
              ))}
            </div>
          ))}
          <button
            onClick={() => setSuppliers([...suppliers, { name: "", whatsapp_number: "", items_supplied: "" }])}
            className="text-xs text-pileup-400 hover:text-pileup-300"
          >+ Add another supplier</button>
          <div className="flex gap-2">
            <button onClick={() => setStep(2)} className="flex-1 py-2.5 rounded-xl bg-secondary text-sm">Skip</button>
            <button onClick={handleSuppliersNext} className="flex-1 py-2.5 rounded-xl bg-pileup-600 text-white text-sm font-semibold">Next →</button>
          </div>
        </div>
      )}

      {/* Step 3: Sales data */}
      {step === 2 && (
        <div className="space-y-4 animate-slide-in">
          {/* Tabs */}
          <div className="flex rounded-xl bg-secondary p-1 gap-1">
            {["csv", "pos", "whatsapp"].map((tab) => (
              <button
                key={tab}
                onClick={() => setSalesTab(tab)}
                className={`flex-1 py-2 rounded-lg text-xs font-semibold transition-all ${salesTab === tab ? "bg-pileup-600 text-white" : "text-muted-foreground hover:text-foreground"}`}
              >
                {tab === "csv" ? "CSV" : tab === "pos" ? "POS" : "Photo"}
              </button>
            ))}
          </div>

          {salesTab === "csv" && (
            <div className="glass-card p-5 space-y-4">
              <div
                {...getRootProps()}
                className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all ${isDragActive ? "border-pileup-500 bg-pileup-500/10" : "border-border hover:border-pileup-500/50"}`}
              >
                <input {...getInputProps()} />
                <Upload size={28} className="mx-auto mb-2 text-muted-foreground" />
                {acceptedFiles[0] ? (
                  <p className="text-sm text-pileup-400 font-medium">{acceptedFiles[0].name}</p>
                ) : (
                  <p className="text-sm text-muted-foreground">Drop CSV or tap to browse</p>
                )}
                <p className="text-xs text-muted-foreground mt-1">Columns: sku_name, qty_sold, sale_date</p>
              </div>
              {uploadResult && (
                <div className="text-sm space-y-1">
                  <p className="text-pileup-400">✓ {uploadResult.inserted} rows imported</p>
                  {uploadResult.errors?.length > 0 && (
                    <p className="text-amber-400">{uploadResult.errors.length} rows skipped</p>
                  )}
                </div>
              )}
              <button
                onClick={handleCSVUpload}
                disabled={!acceptedFiles[0] || uploading}
                className="w-full py-2.5 rounded-xl bg-pileup-600 text-white text-sm font-semibold disabled:opacity-50"
              >
                {uploading ? "Uploading…" : "Upload CSV"}
              </button>
            </div>
          )}

          {salesTab === "pos" && (
            <div className="glass-card p-5 space-y-4">
              <div className="flex items-center gap-2 mb-2">
                <Link size={16} className="text-pileup-400" />
                <p className="text-sm font-semibold">Connect Vyapar / Marg POS</p>
              </div>
              <input
                value={posKey}
                onChange={(e) => setPosKey(e.target.value)}
                placeholder="Paste your Vyapar API key"
                className="w-full bg-secondary rounded-xl px-3 py-2.5 text-sm border border-border focus:border-pileup-500 focus:outline-none"
              />
              <button
                onClick={handlePosSync}
                disabled={!posKey || syncing}
                className="w-full py-2.5 rounded-xl bg-pileup-600 text-white text-sm font-semibold disabled:opacity-50"
              >
                {syncing ? "Syncing…" : "Sync 90 Days"}
              </button>
            </div>
          )}

          {salesTab === "whatsapp" && (
            <div className="glass-card p-5 text-center space-y-4">
              <div className="w-16 h-16 rounded-2xl bg-green-500/20 flex items-center justify-center mx-auto">
                <MessageCircle size={28} className="text-green-400" />
              </div>
              <div>
                <p className="font-semibold">WhatsApp Ledger Photo</p>
                <p className="text-sm text-muted-foreground mt-2">Send a photo of your handwritten ledger to our WhatsApp bot number and we'll extract the sales automatically.</p>
              </div>
              <div className="bg-secondary rounded-xl p-3">
                <p className="text-xs text-muted-foreground">Bot Number</p>
                <p className="text-pileup-400 font-bold text-lg">+91 98765 00000</p>
              </div>
            </div>
          )}

          <button
            onClick={() => navigate("/dashboard")}
            className="w-full py-3 rounded-xl bg-pileup-600 hover:bg-pileup-700 text-white font-bold flex items-center justify-center gap-2 glow-green transition-all"
          >
            <Check size={18} /> Go to Dashboard
          </button>
        </div>
      )}
    </div>
  );
}
