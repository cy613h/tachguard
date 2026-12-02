import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

const LIMIT = 20;
const TYPE_ICONS = { url: "🔗", file: "📎", email: "📧" };

function getCookie(name) {
  const v = document.cookie.match("(^|;)\\s*" + name + "\\s*=\\s*([^;]+)");
  return v ? v.pop() : "";
}

const riskColor = (r) => (r >= 60 ? "#f85149" : r >= 30 ? "#d29922" : "#3fb950");

function History() {
  const navigate = useNavigate();

  const [type, setType] = useState("");
  const [verdict, setVerdict] = useState("");
  const [offset, setOffset] = useState(0);
  const [rows, setRows] = useState(null); // null = still loading
  const [total, setTotal] = useState(0);
  const [error, setError] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);
  const [dialog, setDialog] = useState(null); // { title, message, confirmText, onConfirm }

  const reload = () => setReloadKey((k) => k + 1);

  // Load history whenever filters, page or reloadKey change
  useEffect(() => {
    let cancelled = false;
    let url = `/api/v1/history/?limit=${LIMIT}&offset=${offset}`;
    if (type) url += `&scan_type=${type}`;
    if (verdict) url += `&verdict=${verdict}`;

    fetch(url)
      .then((r) => r.json())
      .then((data) => {
        if (cancelled) return;
        setTotal(data.count);
        setRows(data.results);
        setError(false);
      })
      .catch(() => !cancelled && setError(true));

    return () => { cancelled = true; };
  }, [type, verdict, offset, reloadKey]);

  // Close the dialog with the Escape key
  useEffect(() => {
    if (!dialog) return;
    const onKey = (e) => e.key === "Escape" && setDialog(null);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [dialog]);

  function changePage(dir) {
    setOffset((o) => Math.max(0, o + dir * LIMIT));
  }

  // ── Delete actions (these run after the user confirms) ──────
  async function deleteScan(scanId) {
    try {
      const res = await fetch(`/api/v1/scan/${scanId}/`, {
        method: "DELETE",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
      });
      if (res.ok) reload();
      else alert("Failed to delete scan.");
    } catch (e) {
      alert("Error deleting scan: " + e.message);
    }
  }

  async function clearAllHistory() {
    try {
      const res = await fetch("/api/v1/history/clear/", {
        method: "DELETE",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
      });
      if (res.ok) {
        setOffset(0);
        reload();
      } else {
        alert("Failed to clear history.");
      }
    } catch (e) {
      alert("Error clearing history: " + e.message);
    }
  }

  // ── Open the confirmation dialog ────────────────────────────
  function askDelete(scanId) {
    setDialog({
      title: "Delete this scan?",
      message: "This scan will be permanently removed. This cannot be undone.",
      confirmText: "Delete",
      onConfirm: () => deleteScan(scanId),
    });
  }

  function askClearAll() {
    setDialog({
      title: "Clear all history?",
      message: `All ${total} scans will be permanently deleted. This cannot be undone.`,
      confirmText: "Delete all",
      onConfirm: clearAllHistory,
    });
  }

  function handleConfirm() {
    const action = dialog.onConfirm;
    setDialog(null);
    action();
  }

  const start = total === 0 ? 0 : offset + 1;
  const end = Math.min(offset + LIMIT, total);

  // What goes inside the table body
  let body;
  if (error) {
    body = (
      <tr>
        <td colSpan="6" className="tg-table-msg tg-table-error">Failed to load history.</td>
      </tr>
    );
  } else if (rows === null) {
    body = (
      <tr>
        <td colSpan="6" className="tg-table-msg">Loading...</td>
      </tr>
    );
  } else if (rows.length === 0) {
    body = (
      <tr>
        <td colSpan="6" className="tg-table-msg">No scans found.</td>
      </tr>
    );
  } else {
    body = rows.map((s) => (
      <tr
        key={s.scan_id}
        className="tg-row"
        onClick={() => navigate(`/scan/detail/${s.scan_id}/`)}
      >
        <td>{TYPE_ICONS[s.scan_type] || "?"} {s.scan_type.toUpperCase()}</td>
        <td className="tg-cell-input">{s.input_ref}</td>
        <td>
          <span className={`tg-badge tg-badge-${s.verdict}`}>{s.verdict}</span>
        </td>
        <td style={{ color: riskColor(s.risk_score), fontWeight: 600 }}>
          {s.risk_score}/100
        </td>
        <td className="tg-cell-date">{new Date(s.scanned_at).toLocaleString()}</td>
        <td className="text-end">
          <button
            className="tg-delete"
            title="Delete this scan"
            onClick={(e) => {
              e.stopPropagation();
              askDelete(s.scan_id);
            }}
          >
            🗑️
          </button>
        </td>
      </tr>
    ));
  }

  return (
    <div className="tg-history">
      <h1 className="tg-page-title">Scan History</h1>
      <p className="tg-page-sub">All past scans — newest first. Click any row to view details.</p>

      {/* Filters + Clear All */}
      <div className="tg-filters">
        <div className="tg-filter-group">
          <select
            className="form-select form-select-sm tg-select"
            value={type}
            onChange={(e) => { setType(e.target.value); setOffset(0); }}
          >
            <option value="">All types</option>
            <option value="url">URL</option>
            <option value="file">File</option>
            <option value="email">Email</option>
          </select>

          <select
            className="form-select form-select-sm tg-select"
            value={verdict}
            onChange={(e) => { setVerdict(e.target.value); setOffset(0); }}
          >
            <option value="">All verdicts</option>
            <option value="phishing">Phishing</option>
            <option value="suspicious">Suspicious</option>
            <option value="safe">Safe</option>
          </select>
        </div>

        <button
          className="btn btn-danger tg-btn"
          disabled={total === 0}
          onClick={askClearAll}
        >
          🗑️ Clear All History
        </button>
      </div>

      {/* Table */}
      <div className="tg-table-card">
        <table className="tg-table">
          <thead>
            <tr>
              <th>TYPE</th>
              <th>INPUT</th>
              <th>VERDICT</th>
              <th>RISK</th>
              <th>SCANNED</th>
              <th></th>
            </tr>
          </thead>
          <tbody>{body}</tbody>
        </table>
      </div>

      {/* Pagination */}
      <div className="tg-pagination">
        <span className="tg-muted">Showing {start}–{end} of {total}</span>
        <div className="tg-pagination-buttons">
          <button
            className="btn btn-secondary tg-btn"
            disabled={offset === 0}
            onClick={() => changePage(-1)}
          >
            ← Prev
          </button>
          <button
            className="btn btn-secondary tg-btn"
            disabled={offset + LIMIT >= total}
            onClick={() => changePage(1)}
          >
            Next →
          </button>
        </div>
      </div>

      {/* Confirmation dialog */}
      {dialog && (
        <div className="tg-modal-backdrop" onClick={() => setDialog(null)}>
          <div className="tg-modal" onClick={(e) => e.stopPropagation()}>
            <div className="tg-modal-icon">🗑️</div>
            <h3 className="tg-modal-title">{dialog.title}</h3>
            <p className="tg-modal-text">{dialog.message}</p>
            <div className="tg-modal-actions">
              <button className="btn btn-secondary tg-btn" onClick={() => setDialog(null)}>
                Cancel
              </button>
              <button className="btn btn-danger tg-btn" onClick={handleConfirm}>
                {dialog.confirmText}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default History;