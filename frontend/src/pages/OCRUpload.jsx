import { useState, useRef, useCallback } from "react";
import { useDropzone } from "react-dropzone";
import {
  Camera, Upload, Check, X, AlertTriangle, Edit3,
  Trash2, Plus, Loader2, FileText, CheckCircle2, FileSpreadsheet
} from "lucide-react";
import apiClient from "../lib/apiClient";

const TODAY = new Date().toISOString().split("T")[0];

export default function OCRUpload() {
  // ── State ──────────────────────────────────────────────────────────
  const [tab, setTab] = useState("image"); // image | csv
  const [step, setStep] = useState("upload"); // upload | processing | review | done
  const [imageFile, setImageFile] = useState(null);
  const [imagePreview, setImagePreview] = useState(null);
  const [rawText, setRawText] = useState("");
  const [records, setRecords] = useState([]);
  const [editingIdx, setEditingIdx] = useState(null);
  const [error, setError] = useState(null);
  const [confirmResult, setConfirmResult] = useState(null);
  const [showRawText, setShowRawText] = useState(false);

  // CSV state
  const [csvFile, setCsvFile] = useState(null);
  const [csvUploadResult, setCsvUploadResult] = useState(null);
  const [csvUploading, setCsvUploading] = useState(false);

  // ── Image Dropzone ─────────────────────────────────────────────────
  const onDropImage = useCallback((acceptedFiles) => {
    const file = acceptedFiles[0];
    if (!file) return;
    setImageFile(file);
    setImagePreview(URL.createObjectURL(file));
    setError(null);
    setStep("upload");
  }, []);

  const imageDropzone = useDropzone({
    onDrop: onDropImage,
    accept: { "image/*": [".png", ".jpg", ".jpeg", ".webp", ".bmp"] },
    maxFiles: 1,
    multiple: false,
  });

  // ── CSV Dropzone ───────────────────────────────────────────────────
  const onDropCsv = useCallback((acceptedFiles) => {
    const file = acceptedFiles[0];
    if (!file) return;
    setCsvFile(file);
    setError(null);
    setCsvUploadResult(null);
  }, []);

  const csvDropzone = useDropzone({
    onDrop: onDropCsv,
    accept: { "text/csv": [".csv"] },
    maxFiles: 1,
    multiple: false,
  });

  // ── Upload & Extract (Image OCR) ───────────────────────────────────
  const handleExtract = async () => {
    if (!imageFile) return;
    setStep("processing");
    setError(null);

    try {
      const fd = new FormData();
      fd.append("file", imageFile);
      const { data } = await apiClient.post("/ocr/upload", fd, {
        headers: { "Content-Type": "multipart/form-data" },
        timeout: 120000,
      });

      setRawText(data.raw_text || "");
      const enriched = (data.records || []).map((r, i) => ({
        ...r,
        _id: i,
        _status: "auto",
      }));
      setRecords(enriched);
      setStep("review");
    } catch (e) {
      const msg = e?.response?.data?.detail || e.message || "OCR extraction failed";
      setError(msg);
      setStep("upload");
    }
  };

  // ── Upload CSV ─────────────────────────────────────────────────────
  const handleCSVUpload = async () => {
    if (!csvFile) return;
    setCsvUploading(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append("file", csvFile);
      const { data } = await apiClient.post("/sales/upload", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setCsvUploadResult(data);
    } catch (e) {
      setError(e?.response?.data?.detail || "Upload failed");
    } finally {
      setCsvUploading(false);
    }
  };

  // ── Record editing ─────────────────────────────────────────────────
  const updateRecord = (idx, field, value) => {
    setRecords((prev) =>
      prev.map((r, i) =>
        i === idx
          ? { ...r, [field]: value, _status: r._status === "added" ? "added" : "edited" }
          : r
      )
    );
  };

  const deleteRecord = (idx) => {
    setRecords((prev) => prev.filter((_, i) => i !== idx));
  };

  const addRecord = () => {
    setRecords((prev) => [
      ...prev,
      {
        sku_name: "",
        qty_sold: 0,
        sale_date: TODAY,
        _id: Date.now(),
        _status: "added",
      },
    ]);
    setEditingIdx(records.length);
  };

  // ── Confirm & Save ─────────────────────────────────────────────────
  const handleConfirm = async () => {
    const valid = records.filter((r) => r.sku_name.trim() && r.qty_sold > 0);
    if (valid.length === 0) {
      setError("No valid records to save. Each row needs a name and quantity > 0.");
      return;
    }

    setStep("processing");
    setError(null);

    try {
      const payload = {
        records: valid.map((r) => ({
          sku_name: r.sku_name.trim(),
          qty_sold: Number(r.qty_sold),
          sale_date: r.sale_date,
        })),
      };
      const { data } = await apiClient.post("/ocr/confirm", payload);
      setConfirmResult(data);
      setStep("done");
    } catch (e) {
      const msg = e?.response?.data?.detail || e.message || "Failed to save records";
      setError(msg);
      setStep("review");
    }
  };

  // ── Reset ──────────────────────────────────────────────────────────
  const handleReset = () => {
    setStep("upload");
    setImageFile(null);
    setImagePreview(null);
    setRawText("");
    setRecords([]);
    setEditingIdx(null);
    setError(null);
    setConfirmResult(null);
    setShowRawText(false);
    setCsvFile(null);
    setCsvUploadResult(null);
  };

  // ── Status badge ───────────────────────────────────────────────────
  const StatusBadge = ({ status }) => {
    const styles = {
      auto: "bg-pileup-600/20 text-pileup-400",
      edited: "bg-amber-500/20 text-amber-400",
      added: "bg-blue-500/20 text-blue-400",
    };
    const labels = { auto: "Auto", edited: "Edited", added: "Manual" };
    return (
      <span className={`text-[10px] font-semibold px-1.5 py-0.5 rounded-full ${styles[status] || ""}`}>
        {labels[status] || status}
      </span>
    );
  };

  return (
    <div className="py-4 space-y-4 animate-slide-in">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">📊 Upload Data</h1>
        {step !== "upload" && step !== "processing" && (
          <button
            onClick={handleReset}
            className="text-sm text-muted-foreground hover:text-foreground flex items-center gap-1"
          >
            <X size={14} /> Reset
          </button>
        )}
      </div>
      <p className="text-sm text-muted-foreground">
        Upload your sales data as a CSV file or scan a handwritten/typed ledger image.
      </p>

      {/* Tab Selector */}
      {step === "upload" && (
        <div className="flex gap-2">
          <button
            onClick={() => { setTab("image"); setError(null); }}
            className={`flex-1 py-2.5 rounded-xl text-sm font-semibold flex items-center justify-center gap-2 transition-all ${
              tab === "image"
                ? "bg-pileup-600 text-white glow-green"
                : "bg-secondary text-muted-foreground hover:text-foreground"
            }`}
          >
            <Camera size={16} /> Image Scan
          </button>
          <button
            onClick={() => { setTab("csv"); setError(null); }}
            className={`flex-1 py-2.5 rounded-xl text-sm font-semibold flex items-center justify-center gap-2 transition-all ${
              tab === "csv"
                ? "bg-pileup-600 text-white glow-green"
                : "bg-secondary text-muted-foreground hover:text-foreground"
            }`}
          >
            <FileSpreadsheet size={16} /> CSV Upload
          </button>
        </div>
      )}

      {/* Error Banner */}
      {error && (
        <div className="glass-card p-3 border border-red-500/30 flex items-start gap-2">
          <AlertTriangle size={16} className="text-red-400 mt-0.5 shrink-0" />
          <p className="text-sm text-red-400">{error}</p>
        </div>
      )}

      {/* ═══ CSV TAB ═══ */}
      {step === "upload" && tab === "csv" && (
        <div className="space-y-4">
          <div className="glass-card p-5 space-y-4">
            <div className="text-center mb-2">
              <p className="text-sm font-semibold">Upload Sales CSV</p>
              <p className="text-xs text-muted-foreground mt-1">
                Your CSV should have columns: <span className="font-mono text-pileup-400">sku_name, qty_sold, sale_date</span>
              </p>
            </div>

            <div
              {...csvDropzone.getRootProps()}
              className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all ${
                csvDropzone.isDragActive
                  ? "border-pileup-500 bg-pileup-500/10"
                  : "border-border hover:border-pileup-500/50"
              }`}
            >
              <input {...csvDropzone.getInputProps()} />
              <Upload size={28} className="mx-auto mb-2 text-muted-foreground" />
              {csvFile ? (
                <p className="text-sm text-pileup-400 font-medium">{csvFile.name}</p>
              ) : (
                <p className="text-sm text-muted-foreground">
                  Drop your CSV file or tap to browse
                </p>
              )}
            </div>

            {csvUploadResult && (
              <div className="glass-card p-4 text-center space-y-2 animate-slide-in">
                <CheckCircle2 size={28} className="text-pileup-400 mx-auto" />
                <p className="text-pileup-400 font-semibold">
                  ✓ {csvUploadResult.inserted} rows imported
                </p>
                {csvUploadResult.errors?.length > 0 && (
                  <p className="text-amber-400 text-sm">
                    {csvUploadResult.errors.length} rows skipped
                  </p>
                )}
              </div>
            )}

            {csvFile && !csvUploadResult && (
              <button
                onClick={handleCSVUpload}
                disabled={csvUploading}
                className="w-full py-3 rounded-xl bg-pileup-600 hover:bg-pileup-700 text-white font-semibold disabled:opacity-50 flex items-center justify-center gap-2 transition-colors"
              >
                {csvUploading ? (
                  <><Loader2 size={16} className="animate-spin" /> Uploading…</>
                ) : (
                  <><Upload size={16} /> Upload CSV</>
                )}
              </button>
            )}

            {csvUploadResult && (
              <button
                onClick={handleReset}
                className="w-full py-2.5 rounded-xl bg-secondary hover:bg-secondary/80 text-sm font-semibold transition-colors"
              >
                Upload Another File
              </button>
            )}
          </div>
        </div>
      )}

      {/* ═══ IMAGE TAB — STEP 1: UPLOAD ═══ */}
      {step === "upload" && tab === "image" && (
        <div className="space-y-4">
          <div
            {...imageDropzone.getRootProps()}
            className={`glass-card border-2 border-dashed rounded-2xl p-6 text-center cursor-pointer transition-all ${
              imageDropzone.isDragActive
                ? "border-pileup-500 bg-pileup-500/10"
                : imagePreview
                ? "border-pileup-500/40"
                : "border-border hover:border-pileup-500/50"
            }`}
          >
            <input {...imageDropzone.getInputProps()} />
            {imagePreview ? (
              <div className="space-y-3">
                <img
                  src={imagePreview}
                  alt="Ledger preview"
                  className="max-h-64 mx-auto rounded-xl object-contain"
                />
                <p className="text-xs text-muted-foreground">
                  {imageFile?.name} • Tap to change
                </p>
              </div>
            ) : (
              <div className="py-6 space-y-3">
                <div className="w-16 h-16 rounded-2xl bg-pileup-600/20 flex items-center justify-center mx-auto">
                  <Camera size={28} className="text-pileup-400" />
                </div>
                <p className="font-medium">Drop ledger photo or tap to browse</p>
                <p className="text-xs text-muted-foreground">
                  Supports JPG, PNG, WebP — handwritten or typed
                </p>
              </div>
            )}
          </div>

          {imagePreview && (
            <button
              onClick={handleExtract}
              className="w-full py-3.5 rounded-2xl bg-pileup-600 hover:bg-pileup-700 text-white font-bold text-base flex items-center justify-center gap-2 glow-green transition-all"
            >
              <FileText size={18} /> Extract Sales Data
            </button>
          )}
        </div>
      )}

      {/* ═══ STEP 2: PROCESSING ═══ */}
      {step === "processing" && (
        <div className="glass-card p-8 text-center space-y-4">
          <div className="w-16 h-16 mx-auto relative">
            <Loader2 size={48} className="text-pileup-400 animate-spin mx-auto" />
          </div>
          <div>
            <p className="font-semibold">Processing your data...</p>
            <p className="text-sm text-muted-foreground mt-1">
              Extracting text → Structuring with AI → Almost done
            </p>
          </div>
        </div>
      )}

      {/* ═══ STEP 3: REVIEW ═══ */}
      {step === "review" && (
        <div className="space-y-4">
          {/* Stats bar */}
          <div className="glass-card p-3 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <span className="text-sm font-semibold">{records.length} records extracted</span>
              <button
                onClick={() => setShowRawText(!showRawText)}
                className="text-xs text-pileup-400 hover:underline"
              >
                {showRawText ? "Hide" : "Show"} raw text
              </button>
            </div>
            <button
              onClick={addRecord}
              className="flex items-center gap-1 text-xs text-pileup-400 hover:text-pileup-300"
            >
              <Plus size={12} /> Add Row
            </button>
          </div>

          {/* Raw text panel */}
          {showRawText && rawText && (
            <div className="glass-card p-3">
              <p className="text-[10px] text-muted-foreground mb-1 font-semibold uppercase tracking-wider">
                Raw OCR Output
              </p>
              <pre className="text-xs text-muted-foreground whitespace-pre-wrap max-h-40 overflow-y-auto font-mono bg-secondary rounded-lg p-2">
                {rawText}
              </pre>
            </div>
          )}

          {/* Image preview (small) */}
          {imagePreview && (
            <div className="glass-card p-2">
              <img
                src={imagePreview}
                alt="Original ledger"
                className="max-h-32 mx-auto rounded-lg object-contain opacity-80"
              />
            </div>
          )}

          {/* Records table */}
          <div className="space-y-2">
            {records.map((rec, idx) => (
              <div
                key={rec._id}
                className={`glass-card p-3 space-y-2 transition-all ${
                  editingIdx === idx ? "ring-1 ring-pileup-500/50" : ""
                }`}
              >
                {/* Header row */}
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="text-xs text-muted-foreground font-mono">
                      #{idx + 1}
                    </span>
                    <StatusBadge status={rec._status} />
                  </div>
                  <div className="flex items-center gap-1">
                    <button
                      onClick={() => setEditingIdx(editingIdx === idx ? null : idx)}
                      className="p-1 rounded-lg hover:bg-secondary text-muted-foreground hover:text-pileup-400 transition-colors"
                      title="Edit"
                    >
                      <Edit3 size={12} />
                    </button>
                    <button
                      onClick={() => deleteRecord(idx)}
                      className="p-1 rounded-lg hover:bg-red-500/20 text-muted-foreground hover:text-red-400 transition-colors"
                      title="Delete"
                    >
                      <Trash2 size={12} />
                    </button>
                  </div>
                </div>

                {/* Editing mode */}
                {editingIdx === idx ? (
                  <div className="grid grid-cols-3 gap-2">
                    <div>
                      <label className="text-[10px] text-muted-foreground block mb-0.5">
                        Item Name
                      </label>
                      <input
                        value={rec.sku_name}
                        onChange={(e) => updateRecord(idx, "sku_name", e.target.value)}
                        className="w-full bg-secondary rounded-lg px-2 py-1.5 text-sm border border-border focus:border-pileup-500 focus:outline-none"
                        autoFocus
                      />
                    </div>
                    <div>
                      <label className="text-[10px] text-muted-foreground block mb-0.5">
                        Qty Sold
                      </label>
                      <input
                        type="number"
                        value={rec.qty_sold}
                        onChange={(e) => updateRecord(idx, "qty_sold", Number(e.target.value))}
                        className="w-full bg-secondary rounded-lg px-2 py-1.5 text-sm border border-border focus:border-pileup-500 focus:outline-none"
                        min="0"
                      />
                    </div>
                    <div>
                      <label className="text-[10px] text-muted-foreground block mb-0.5">
                        Date
                      </label>
                      <input
                        type="date"
                        value={rec.sale_date}
                        onChange={(e) => updateRecord(idx, "sale_date", e.target.value)}
                        className="w-full bg-secondary rounded-lg px-2 py-1.5 text-sm border border-border focus:border-pileup-500 focus:outline-none"
                      />
                    </div>
                  </div>
                ) : (
                  /* Display mode */
                  <div
                    className="flex items-center justify-between cursor-pointer"
                    onClick={() => setEditingIdx(idx)}
                  >
                    <span className="font-medium text-sm">{rec.sku_name || "(empty)"}</span>
                    <div className="flex items-center gap-3 text-sm">
                      <span className="text-muted-foreground">
                        × <span className="font-semibold text-foreground">{rec.qty_sold}</span>
                      </span>
                      <span className="text-xs text-muted-foreground">{rec.sale_date}</span>
                    </div>
                  </div>
                )}
              </div>
            ))}

            {records.length === 0 && (
              <div className="text-center py-8 text-muted-foreground">
                <p className="text-sm">No records extracted.</p>
                <button onClick={addRecord} className="text-pileup-400 text-sm mt-2 hover:underline">
                  + Add records manually
                </button>
              </div>
            )}
          </div>

          {/* Confirm button */}
          {records.length > 0 && (
            <button
              onClick={handleConfirm}
              className="w-full py-3.5 rounded-2xl bg-pileup-600 hover:bg-pileup-700 text-white font-bold text-base flex items-center justify-center gap-2 glow-green transition-all"
            >
              <Check size={18} /> Confirm & Save {records.length} Records
            </button>
          )}
        </div>
      )}

      {/* ═══ STEP 4: DONE ═══ */}
      {step === "done" && confirmResult && (
        <div className="glass-card p-6 text-center space-y-4 animate-slide-in">
          <div className="w-16 h-16 rounded-2xl bg-pileup-600/20 flex items-center justify-center mx-auto">
            <CheckCircle2 size={32} className="text-pileup-400" />
          </div>
          <div>
            <p className="font-bold text-lg">Sales Data Saved!</p>
            <p className="text-pileup-400 font-semibold mt-1">
              {confirmResult.inserted} records imported successfully
            </p>
            {confirmResult.errors?.length > 0 && (
              <div className="mt-3 space-y-1">
                <p className="text-amber-400 text-sm font-medium">
                  {confirmResult.errors.length} records skipped:
                </p>
                <div className="max-h-32 overflow-y-auto text-left">
                  {confirmResult.errors.map((err, i) => (
                    <p key={i} className="text-xs text-muted-foreground">
                      • <span className="font-medium">{err.sku_name}</span>: {err.error}
                    </p>
                  ))}
                </div>
              </div>
            )}
          </div>
          <p className="text-xs text-muted-foreground">
            This data will be used in your next demand forecast calculation.
          </p>
          <button
            onClick={handleReset}
            className="w-full py-3 rounded-xl bg-secondary hover:bg-secondary/80 text-sm font-semibold transition-colors"
          >
            Upload More Data
          </button>
        </div>
      )}
    </div>
  );
}
