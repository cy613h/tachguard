import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

const LIMIT = 20;
const TYPE_LABEL = { url: "URL", file: "File", email: "Email" };

function getCookie(name) {
  const v = document.cookie.match("(^|;)\\s*" + name + "\\s*=\\s*([^;]+)");
  return v ? v.pop() : "";
}

function formatBytes(n) {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

const riskColor = (r) => (r >= 60 ? "#f85149" : r >= 30 ? "#d29922" : "#3fb950");

function Downloads() {
  const navigate = useNavigate();
  const { download: downloadReport, openSignIn } = useAuth();

  const [format, setFormat] = useState("");
  const [offset, setOffset] = useState(0);
  const [rows, setRows] = useState(null); // null = still loading
  const [total, setTotal] = useState(0);
  const [error, setError] = useState(false);
  const [needsSignIn, setNeedsSignIn] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);
  const [dialog, setDialog] = useState(null); // { title, message, confirmText, onConfirm }

  const reload = () => setReloadKey((k) => k + 1);

  useEffect(() => {
    let cancelled = false;
    let url = `/api/v1/downloads/?limit=${LIMIT}&offset=${offset}`;
    if (format) url += `&format=${format}`;

    fetch(url)
      .then((r) => {
        if (r.status === 401) return { signedOut: true };
        return r.json();
      })
      .then((data) => {
        if (cancelled) return;
        if (data.signedOut) {
          setNeedsSignIn(true);
          setRows([]);
          return;
        }
        setNeedsSignIn(false);
        setTotal(data.count);
        setRows(data.results);
        setError(false);
      })
      .catch(() => !cancelled && setError(true));

    return () => { cancelled = true; };
  }, [format, offset, reloadKey]);

  useEffect(() => {
    if (!dialog) return;
    const onKey = (e) => e.key === "Escape" && setDialog(null);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [dialog]);

  // Downloads the report again (this adds a new entry to the history)
  async function downloadAgain(d) {
    try {
      if (await downloadReport(d.scan_id, d.format)) reload();
    } catch (e) {
      alert("Could not download the report: " + e.message);
    }
  }

  async function removeOne(id) {
    try {
      const res = await fetch(`/api/v1/downloads/${id}/`, {
        method: "DELETE",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
      });
      if (res.ok) reload();
      else alert("Failed to remove this entry.");
    } catch (e) {
      alert("Error: " + e.message);
    }
  }

  async function clearAll() {
    try {
      const res = await fetch("/api/v1/downloads/clear/", {
        method: "DELETE",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
      });
      if (res.ok) {
        setOffset(0);
        reload();
      } else {
        alert("Failed to clear the download history.");
      }
    } catch (e) {
      alert("Error: " + e.message);
    }
  }

  function askRemove(id) {
    setDialog({
      title: "Remove this entry?",
      message: "It is removed from your download history. The scan itself is not deleted.",
      confirmText: "Remove",
      onConfirm: () => removeOne(id),
    });
  }

  function askClear() {
    setDialog({
      title: "Clear download history?",
      message: `All ${total} entries will be removed. Your scans are not deleted.`,
      confirmText: "Clear all",
      onConfirm: clearAll,
    });
  }

  function handleConfirm() {
    const action = dialog.onConfirm;
    setDialog(null);
    action();
  }

  const start = total === 0 ? 0 : offset + 1;
  const end = Math.min(offset + LIMIT, total);

  let body;
  if (needsSignIn) {
    body = (
      <tr>
        <td colSpan="6" className="tg-table-msg">
          Sign in to see the reports you have downloaded.{" "}
          <button className="tg-link-btn" onClick={() => openSignIn("Sign in to see your downloads")}>
            Sign in
          </button>
        </td>
      </tr>
    );
  } else if (error) {
    body = (
      <tr><td colSpan="6" className="tg-table-msg tg-table-error">Failed to load downloads.</td></tr>
    );
  } else if (rows === null) {
    body = <tr><td colSpan="6" className="tg-table-msg">Loading...</td></tr>;
  } else if (rows.length === 0) {
    body = (
      <tr>
        <td colSpan="6" className="tg-table-msg">
          No downloads yet. Open a scan report and choose Download PDF or JSON.
        </td>
      </tr>
    );
  } else {
    body = rows.map((d) => (
      <tr
        key={d.id}
        className="tg-row"
        onClick={() => d.scan_id && navigate(`/scan/detail/${d.scan_id}/`)}
      >
        <td>
          <div className="tg-cell-input">{d.filename}</div>
          <div className="tg-cell-date">{d.format.toUpperCase()} · {formatBytes(d.size_bytes)}</div>
        </td>
        <td>
          <div className="tg-cell-input">{d.input_ref}</div>
          <div className="tg-cell-date">
            {TYPE_LABEL[d.scan_type] || d.scan_type}
            {!d.scan_id && " · scan deleted"}
          </div>
        </td>
        <td><span className={`tg-badge tg-badge-${d.verdict}`}>{d.verdict}</span></td>
        <td style={{ color: riskColor(d.risk_score), fontWeight: 600 }}>{d.risk_score}/100</td>
        <td className="tg-cell-date">{new Date(d.downloaded_at).toLocaleString()}</td>
        <td className="text-end tg-row-actions">
          {d.scan_id && (
            <button
              className="tg-link-btn"
              onClick={(e) => { e.stopPropagation(); downloadAgain(d); }}
            >
              Download again
            </button>
          )}
          <button
            className="tg-link-btn tg-link-danger"
            onClick={(e) => { e.stopPropagation(); askRemove(d.id); }}
          >
            Remove
          </button>
        </td>
      </tr>
    ));
  }

  return (
    <div className="tg-history">
      <h1 className="tg-page-title">Downloads</h1>
      <p className="tg-page-sub">Every report you have downloaded, newest first.</p>

      <div className="tg-filters">
        <div className="tg-filter-group">
          <select
            className="form-select form-select-sm tg-select"
            value={format}
            onChange={(e) => { setFormat(e.target.value); setOffset(0); }}
          >
            <option value="">All formats</option>
            <option value="pdf">PDF</option>
            <option value="json">JSON</option>
          </select>
        </div>
        <button className="btn btn-danger tg-btn" disabled={total === 0} onClick={askClear}>
          Clear history
        </button>
      </div>

      <div className="tg-table-card">
        <table className="tg-table">
          <thead>
            <tr>
              <th>FILE</th>
              <th>SCAN</th>
              <th>VERDICT</th>
              <th>RISK</th>
              <th>DOWNLOADED</th>
              <th></th>
            </tr>
          </thead>
          <tbody>{body}</tbody>
        </table>
      </div>

      <div className="tg-pagination">
        <span className="tg-muted">Showing {start}–{end} of {total}</span>
        <div className="tg-pagination-buttons">
          <button className="btn btn-secondary tg-btn" disabled={offset === 0}
            onClick={() => setOffset((o) => Math.max(0, o - LIMIT))}>
            ← Prev
          </button>
          <button className="btn btn-secondary tg-btn" disabled={offset + LIMIT >= total}
            onClick={() => setOffset((o) => o + LIMIT)}>
            Next →
          </button>
        </div>
      </div>

      {dialog && (
        <div className="tg-modal-backdrop" onClick={() => setDialog(null)}>
          <div className="tg-modal" onClick={(e) => e.stopPropagation()}>
            <h3 className="tg-modal-title">{dialog.title}</h3>
            <p className="tg-modal-text">{dialog.message}</p>
            <div className="tg-modal-actions">
              <button className="btn btn-secondary tg-btn" onClick={() => setDialog(null)}>Cancel</button>
              <button className="btn btn-danger tg-btn" onClick={handleConfirm}>{dialog.confirmText}</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default Downloads; 