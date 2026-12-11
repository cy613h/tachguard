import { Link } from "react-router-dom";
import { useEffect, useRef, useState } from "react";

function getCookie(name) {
  const v = document.cookie.match("(^|;)\\s*" + name + "\\s*=\\s*([^;]+)");
  return v ? v.pop() : "";
}

const riskColor = (r) => (r >= 60 ? "#f85149" : r >= 30 ? "#d29922" : "#3fb950");

const TABS = [
  { id: "url", label: "🔗 URL" },
  { id: "file", label: "📎 File" },
  { id: "email", label: "📧 Email" },
];

const MAX_FOLDER_FILES = 50;   // keeps folder scans fast and inside the free AI limits
const MAX_FILE_MB = 100; 

function formatBytes(n) {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

// Reads every file inside a dropped folder, including subfolders
async function collectFiles(entry, out = []) {
  if (entry.isFile) {
    out.push(await new Promise((res, rej) => entry.file(res, rej)));
  } else if (entry.isDirectory) {
    const reader = entry.createReader();
    let batch;
    do {
      batch = await new Promise((res, rej) => reader.readEntries(res, rej));
      for (const child of batch) await collectFiles(child, out);
    } while (batch.length > 0);
  }
  return out;
}

function Scan() {
  const [tab, setTab] = useState("url");
  const [url, setUrl] = useState("");
  const [email, setEmail] = useState("");
  const [selectedFile, setSelectedFile] = useState(null);
  const [dragging, setDragging] = useState(false);

  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null); // { data, label }
  const [barWidth, setBarWidth] = useState(0);

  const [folderProgress, setFolderProgress] = useState(null); // { text, pct }
  const [folderResults, setFolderResults] = useState(null);

  const [noFileDialog, setNoFileDialog] = useState(false);
  const [tooBig, setTooBig] = useState(null); // a chosen file that is over the limit
  const [pendingFolder, setPendingFolder] = useState(null); // { name, files } waiting for confirmation

  const fileInputRef = useRef(null);
  const folderInputRef = useRef(null);
  const emlRef = useRef(null);

  // Animate the risk bar when a result arrives
  useEffect(() => {
    if (!result) return;
    setBarWidth(0);
    const t = setTimeout(() => setBarWidth(result.data.risk_score ?? 0), 50);
    return () => clearTimeout(t);
  }, [result]);

  // Close the popups with the Escape key
  useEffect(() => {
  if (!noFileDialog && !pendingFolder && !tooBig) return;
  const onKey = (e) => {
    if (e.key === "Escape") {
      setNoFileDialog(false);
      setPendingFolder(null);
      setTooBig(null);
    }
  };
  window.addEventListener("keydown", onKey);
  return () => window.removeEventListener("keydown", onKey);
}, [noFileDialog, pendingFolder, tooBig]);

  function switchTab(id) {
    setTab(id);
    setResult(null);
  }

  function startLoading() {
    setLoading(true);
    setResult(null);
  }

  function showResult(data, label) {
    setLoading(false);
    if (!data || data.error) {
      alert("Scan error: " + (data?.detail || "Unknown error"));
      return;
    }
    setResult({ data, label });
  }

  function pickFile() {
    setNoFileDialog(false);
    fileInputRef.current.click();
  }

  async function handleDrop(e) {
    e.preventDefault();
    setDragging(false);

    // Read the dropped items right away, before any await
    const items = Array.from(e.dataTransfer.items || []);
    const entries = items.map((i) => i.webkitGetAsEntry?.()).filter(Boolean);

    // A folder was dropped: scan everything inside it
    const dir = entries.find((en) => en.isDirectory);
    if (dir) {
      const files = [];
      for (const en of entries) await collectFiles(en, files);
      if (files.length > 0) setPendingFolder({ name: dir.name, files });
      return;
    }

    const file = e.dataTransfer.files[0];
    if (file) setSelectedFile(file);
  }

  function loadEml(e) {
    const file = e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => setEmail(String(reader.result));
    reader.readAsText(file);
    e.target.value = "";
  }

  async function scanURL() {
    const value = url.trim();
    if (!value) { alert("Please enter a URL."); return; }
    startLoading();
    try {
      const res = await fetch("/api/v1/scan/url/", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": getCookie("csrftoken") },
        body: JSON.stringify({ url: value }),
      });
      showResult(await res.json(), value);
    } catch (e) {
      setLoading(false);
      alert("Scan failed: " + e.message);
    }
  }

  async function scanFile() {
    if (!selectedFile) { setNoFileDialog(true); return; }
    if (selectedFile.size > MAX_FILE_MB * 1024 * 1024) { setTooBig(selectedFile); return; }
    startLoading();
    const form = new FormData();
    form.append("file", selectedFile);
    try {
      const res = await fetch("/api/v1/scan/file/", {
        method: "POST",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
        body: form,
      });
      showResult(await res.json(), selectedFile.name);
    } catch (e) {
      setLoading(false);
      alert("Scan failed: " + e.message);
    }
  }

  function handleFolderSelect(e) {
    const files = Array.from(e.target.files);
    e.target.value = ""; // lets you pick the same folder again later
    if (files.length === 0) return;
    const name = files[0].webkitRelativePath?.split("/")[0] || "Selected folder";
    setPendingFolder({ name, files });
  }

  function confirmFolder() {
    const { files } = pendingFolder;
    setPendingFolder(null);
    scanFolder(files.slice(0, MAX_FOLDER_FILES));
  }

  async function scanFolder(files) {
    if (files.length === 0) return;

    setResult(null);
    setFolderResults(null);

    const results = [];
    for (let i = 0; i < files.length; i++) {
      const file = files[i];
      if (file.size > MAX_FILE_MB * 1024 * 1024) {
  results.push({
    name: file.name, verdict: "error", risk_score: 0,
    explanation: `Skipped: larger than ${MAX_FILE_MB} MB.`,
  });
  continue;
}
      setFolderProgress({
        text: `Scanning ${i + 1} of ${files.length}: ${file.name}`,
        pct: ((i + 1) / files.length) * 100,
      });
      try {
        const form = new FormData();
        form.append("file", file);
        const res = await fetch("/api/v1/scan/file/", {
          method: "POST",
          headers: { "X-CSRFToken": getCookie("csrftoken") },
          body: form,
        });
        const data = await res.json();
        results.push({ name: file.name, ...data });
      } catch (err) {
        results.push({ name: file.name, verdict: "error", risk_score: 0, error: err.message });
      }
    }

    setFolderProgress(null);
    setFolderResults(results);
  }

  async function scanEmail() {
    const raw = email.trim();
    if (!raw) { alert("Please paste an email."); return; }
    startLoading();
    try {
      const res = await fetch("/api/v1/scan/email/", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": getCookie("csrftoken") },
        body: JSON.stringify({ raw }),
      });
      const data = await res.json();
      showResult(data, data.subject || "Email scan");
    } catch (e) {
      setLoading(false);
      alert("Scan failed: " + e.message);
    }
  }

  const data = result?.data;
  const risk = data?.risk_score ?? 0;
  const verdict = data?.verdict ?? "suspicious";

  return (
    <div className="tg-scan">
      <h1 className="tg-page-title">Scan</h1>
      <p className="tg-page-sub">Scan a URL, upload a file, or paste an email for analysis.</p>

      {/* Tabs */}
      <div className="tg-tabs">
        {TABS.map((t) => (
          <button
            key={t.id}
            className={`tg-tab ${tab === t.id ? "active" : ""}`}
            onClick={() => switchTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* URL tab */}
      {tab === "url" && (
        <div className="tg-panel">
          <div className="tg-panel-title">Scan a URL</div>
          <input
            type="url"
            className="form-control mb-3"
            placeholder="https://example.com"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
          />
          <button className="btn btn-primary tg-btn" onClick={scanURL}>⚡ Scan URL</button>
        </div>
      )}

      {/* File tab */}
      {tab === "file" && (
        <div className="tg-panel">
          <div className="tg-panel-title">Scan a File</div>

          <div
            className={`tg-drop ${dragging ? "dragging" : selectedFile ? "has-file" : ""}`}
            onClick={() => fileInputRef.current.click()}
            onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={handleDrop}
          >
            <div className="tg-drop-icon">📂</div>
            <div className="tg-drop-title">Drop a file or a whole folder here</div>
            <div className="tg-muted">or click to browse — zip files are opened safely, max {MAX_FILE_MB} MB</div>
            <input
              type="file"
              ref={fileInputRef}
              className="d-none"
              onClick={(e) => e.stopPropagation()}
              onChange={(e) => e.target.files[0] && setSelectedFile(e.target.files[0])}
            />
          </div>

          {selectedFile && (
            <div className="tg-muted mt-2">
              {`Selected: ${selectedFile.name} (${(selectedFile.size / 1024).toFixed(1)} KB)`}
            </div>
          )}

          <div className="tg-actions">
            <button className="btn btn-primary tg-btn" onClick={scanFile}>⚡ Scan File</button>
            <button className="btn btn-secondary tg-btn" onClick={() => folderInputRef.current.click()}>
              📁 Select Folder
            </button>
          </div>

          <input
            type="file"
            ref={folderInputRef}
            webkitdirectory=""
            directory=""
            multiple
            className="d-none"
            onChange={handleFolderSelect}
          />

          {/* Folder progress */}
          {folderProgress && (
            <div className="mt-3">
              <div className="tg-muted">{folderProgress.text}</div>
              <div className="tg-bar-track mt-2">
                <div className="tg-bar-fill" style={{ width: `${folderProgress.pct}%`, background: "#ffffff" }} />
              </div>
            </div>
          )}

          {/* Folder results */}
          {folderResults && (
            <div className="tg-folder mt-3">
              <div className="tg-panel-title">Folder Scan Results — {folderResults.length} files</div>
              <div className="tg-muted">
                {folderResults.filter((r) => r.verdict === "phishing").length} phishing ·{" "}
                {folderResults.filter((r) => r.verdict === "suspicious").length} suspicious ·{" "}
                {folderResults.filter((r) => r.verdict === "safe").length} safe
              </div>

              {folderResults.map((r, i) => {
                const v = r.verdict || "error";
                return (
                  <div key={i} className="tg-folder-row">
                    <div className="tg-folder-head">
                      <span className="tg-folder-name">{r.name}</span>
                      <div className="tg-folder-meta">
                        {r.scan_id && (
                          <Link className="tg-report-link" style={{ margin: 0 }} to={`/scan/detail/${r.scan_id}`}>
                            Report →
                          </Link>
                        )}
                        <span className={`tg-badge tg-badge-${v}`}>{v}</span>
                        <span style={{ color: riskColor(r.risk_score), fontWeight: 600 }}>
                          {r.risk_score ?? "—"}/100
                        </span>
                      </div>
                    </div>
                    {r.explanation && <div className="tg-folder-text">{r.explanation}</div>}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Email tab */}
      {tab === "email" && (
        <div className="tg-panel">
          <div className="tg-panel-title">Scan an Email</div>
          <textarea
            rows="8"
            className="form-control mb-3"
            placeholder="Paste raw email here, or upload a .eml file..."
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <div className="d-flex gap-2">
            <button className="btn btn-primary tg-btn" onClick={scanEmail}>⚡ Scan Email</button>
            <button className="btn btn-secondary tg-btn" onClick={() => emlRef.current.click()}>
              📎 Upload .eml
            </button>
          </div>
          <input type="file" accept=".eml,.txt" ref={emlRef} className="d-none" onChange={loadEml} />
        </div>
      )}

      {/* Loading */}
      {loading && (
        <div className="text-center py-4">
          <div className="spinner-border text-light" role="status"></div>
          <div className="tg-muted mt-2">Scanning...</div>
        </div>
      )}

      {/* Result */}
      {result && (
        <div className="tg-panel">
          <div className="tg-result-head">
            <div>
              <span className={`tg-badge tg-badge-${verdict}`}>
                {verdict.charAt(0).toUpperCase() + verdict.slice(1)}
              </span>
              <span className="tg-muted ms-2">{data.confidence}% confidence</span>
            </div>
            <div className="tg-score" style={{ color: riskColor(risk) }}>{risk}/100</div>
          </div>

          <div className="tg-muted mb-3">{result.label}</div>
          <Link className="tg-report-link" to={`/scan/detail/${data.scan_id}`}>View full report →</Link>

          <div className="tg-bar-track">
            <div className="tg-bar-fill" style={{ width: barWidth + "%", background: riskColor(risk) }} />
          </div>

          {data.explanation && (
            <div className="mt-3">
              <div className="tg-label">AI EXPLANATION</div>
              <div className="tg-explain">{data.explanation}</div>
            </div>
          )}

          <div className="mt-3">
            <div className="tg-label">DETECTED SIGNALS</div>
            {(data.signals || []).length === 0 ? (
              <span className="tg-muted">No signals detected.</span>
            ) : (
              data.signals.map((s, i) => (
                <div key={i} className="tg-signal">
                  <span className={`tg-sev tg-sev-${s.severity}`}>{s.severity.toUpperCase()}</span>
                  <span>{s.label}</span>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* Popup: no file selected */}
      {noFileDialog && (
        <div className="tg-modal-backdrop" onClick={() => setNoFileDialog(false)}>
          <div className="tg-modal" onClick={(e) => e.stopPropagation()}>
            <div className="tg-modal-icon tg-modal-icon-info">📂</div>
            <h3 className="tg-modal-title">You have not selected any file</h3>
            <p className="tg-modal-text">Choose a file from your computer and we will scan it.</p>
            <div className="tg-modal-actions">
              <button className="btn btn-secondary tg-btn" onClick={() => setNoFileDialog(false)}>
                Cancel
              </button>
              <button className="btn btn-primary tg-btn" onClick={pickFile}>
                Select File
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Popup: confirm after a folder is chosen */}
      {pendingFolder && (() => {
        const total = pendingFolder.files.length;
        const size = pendingFolder.files.reduce((n, f) => n + f.size, 0);
        const toScan = Math.min(total, MAX_FOLDER_FILES);
        return (
          <div className="tg-modal-backdrop" onClick={() => setPendingFolder(null)}>
            <div className="tg-modal" onClick={(e) => e.stopPropagation()}>
              <div className="tg-modal-icon tg-modal-icon-info">📁</div>
              <h3 className="tg-modal-title">Scan this folder?</h3>

              <div className="tg-folder-chip">📁 {pendingFolder.name}</div>
              <div className="tg-folder-stats">
                <strong>{total}</strong> {total === 1 ? "file" : "files"} · {formatBytes(size)}
              </div>

              <p className="tg-modal-text">
                Each file is checked one by one. Zip files are inspected safely in memory:
                nothing is extracted, opened or run.
              </p>
              {total > MAX_FOLDER_FILES && (
                <div className="tg-callout tg-modal-note">
                  To keep scans fast, only the first {MAX_FOLDER_FILES} files will be scanned.
                </div>
              )}

              <div className="tg-modal-actions">
                <button className="btn btn-secondary tg-btn" onClick={() => setPendingFolder(null)}>
                  Cancel
                </button>
                <button className="btn btn-primary tg-btn" onClick={confirmFolder}>
                  Scan {toScan} {toScan === 1 ? "file" : "files"}
                </button>
              </div>
            </div>
          </div>
        );
      })()}

      {tooBig && (
  <div className="tg-modal-backdrop" onClick={() => setTooBig(null)}>
    <div className="tg-modal" onClick={(e) => e.stopPropagation()}>
      <div className="tg-modal-icon tg-modal-icon-info">📦</div>
      <h3 className="tg-modal-title">This file is too large</h3>
      <div className="tg-folder-chip">{tooBig.name}</div>
      <div className="tg-folder-stats">
        {formatBytes(tooBig.size)} · the limit is {MAX_FILE_MB} MB
      </div>
      <div className="tg-modal-actions">
        <button className="btn btn-primary tg-btn" onClick={() => setTooBig(null)}>OK</button>
      </div>
    </div>
  </div>
)}
    </div>
  );
}

export default Scan;