import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

function getCookie(name) {
  const v = document.cookie.match("(^|;)\\s*" + name + "\\s*=\\s*([^;]+)");
  return v ? v.pop() : "";
}

const TYPE_LABEL = { url: "URL", file: "File", email: "Email" };
const SOURCE_LABEL = { rules: "Rule-based checks", llm: "AI analysis", ml: "ML model" };
const SRC_NAME = { rules: "Rules", ai: "AI" };
const SEV_ORDER = { high: 0, medium: 1, low: 2 };
const SEV_CLASS = { high: "dd-h", medium: "dd-a", low: "dd-g" };
const SEV_LABEL = { high: "High", medium: "Medium", low: "Low" };
const VERDICT = {
  safe: { label: "Safe", cls: "dd-g", color: "#56d364" },
  suspicious: { label: "Suspicious", cls: "dd-a", color: "#e3b341" },
  phishing: { label: "Phishing", cls: "dd-h", color: "#ff7b72" },
};

const scoreColor = (s) => (s >= 60 ? "#ff7b72" : s >= 30 ? "#e3b341" : "#56d364");
const scoreClass = (s) => (s >= 60 ? "dd-h" : s >= 30 ? "dd-a" : "dd-g");

function formatBytes(n) {
  if (n == null) return "—";
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

/* ---------- Small pieces ---------- */

function Gauge({ score, color }) {
  const [shown, setShown] = useState(0);
  useEffect(() => {
    const t = setTimeout(() => setShown(score), 120);
    return () => clearTimeout(t);
  }, [score]);

  const r = 54;
  const c = 2 * Math.PI * r;

  return (
    <div className="dd-gauge">
      <svg viewBox="0 0 140 140" role="img" aria-label={`Risk score ${score} out of 100`}>
        <circle cx="70" cy="70" r={r} className="dd-g-track" />
        <circle
          cx="70" cy="70" r={r}
          className="dd-g-fill"
          stroke={color}
          strokeDasharray={c}
          strokeDashoffset={c - (c * shown) / 100}
          transform="rotate(-90 70 70)"
        />
        <text x="70" y="77" textAnchor="middle" className="dd-g-num" fill={color}>{score}</text>
        <text x="70" y="94" textAnchor="middle" className="dd-g-of">out of 100</text>
      </svg>
    </div>
  );
}

function Scale({ score }) {
  const pos = Math.max(0, Math.min(100, score));
  return (
    <>
      <div className="dd-scale">
        <span className="dd-seg dd-seg-safe" />
        <span className="dd-seg dd-seg-warn" />
        <span className="dd-seg dd-seg-bad" />
        <span className="dd-marker" style={{ left: `${pos}%` }} />
      </div>
      <div className="dd-scale-labels dd-mut">
        <span style={{ width: "30%" }}>Safe</span>
        <span style={{ width: "30%" }}>Suspicious</span>
        <span style={{ width: "40%" }}>Phishing</span>
      </div>
    </>
  );
}

function ScorePill({ score }) {
  return <span className={`dd-pill ${scoreClass(score)}`}>{score}</span>;
}

function Kv({ label, children }) {
  return (
    <div className="dd-kv">
      <div className="dd-mut">{label}</div>
      <div className="dd-kv-val">{children || "—"}</div>
    </div>
  );
}

function AuthPill({ name, value }) {
  const cls = value === "pass" ? "dd-g" : value ? "dd-h" : "dd-n";
  return <span className={`dd-pill ${cls}`}>{name} {value || "none"}</span>;
}

/* ---------- Page ---------- */

function Detail() {
  const { id: scanId } = useParams();
  const navigate = useNavigate();
  const { download: downloadReport } = useAuth();

  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setData(null);
    setFailed(false);
    fetch(`/api/v1/scan/${scanId}/`)
      .then((r) => r.json())
      .then((d) => {
        if (cancelled) return;
        if (d.error) setFailed(true);
        else setData(d);
      })
      .catch(() => !cancelled && setFailed(true));
    return () => { cancelled = true; };
  }, [scanId]);

  useEffect(() => {
    if (!confirmDelete) return;
    const onKey = (e) => e.key === "Escape" && setConfirmDelete(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [confirmDelete]);

  async function deleteScan() {
    setConfirmDelete(false);
    try {
      const res = await fetch(`/api/v1/scan/${scanId}/`, {
        method: "DELETE",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
      });
      if (res.ok) navigate("/history");
      else alert("Failed to delete scan.");
    } catch (e) {
      alert("Error deleting scan: " + e.message);
    }
  }

  // Scanning is free and anonymous, but a report download asks the visitor to sign in first
  async function download(format) {
    try {
      await downloadReport(scanId, format);
    } catch (e) {
      alert("Could not download the report: " + e.message);
    }
  }

  const back = (
    <Link to="/history" className="dd-back">
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M15 18l-6-6 6-6" />
      </svg>
      History
    </Link>
  );

  if (failed) {
    return (
      <div className="dd">
        {back}
        <div className="dd-state dd-state-error">Couldn’t load this scan.</div>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="dd">
        {back}
        <div className="dd-state">
          <div className="spinner-border text-light" role="status"></div>
          <div className="mt-2">Loading scan…</div>
        </div>
      </div>
    );
  }

  const risk = data.risk_score ?? 0;
  const v = VERDICT[data.verdict] || { label: "Unknown", cls: "dd-n", color: "#9aa5d8" };
  const type = data.scan_type || "";
  const details = data.details || {};
  const file = details.file;
  const email = details.email;
  const children = details.children || [];
  const links = [...(details.links || [])].sort((a, b) => b.score - a.score).slice(0, 10);
  const attachments = email?.attachments || [];

  const signals = [...(data.signals || [])].sort(
    (a, b) => (SEV_ORDER[a.severity] ?? 3) - (SEV_ORDER[b.severity] ?? 3)
  );
  const count = (sev) => signals.filter((s) => s.severity === sev).length;
  const hasSource = signals.some((s) => s.source);

  const breakdown = data.breakdown || [];
  const floor = breakdown.find((b) => b.source === "safety_floor");
  const parts = breakdown.filter((b) => b.source !== "safety_floor");

  const scanned = data.scanned_at ? new Date(data.scanned_at).toLocaleString() : "—";
  const shortId = String(data.scan_id || scanId).slice(0, 8);

  return (
    <div className="dd">
      {/* Header */}
      <div className="dd-head">
        <div className="dd-head-main">
          {back}
          <h1 className="dd-h1">{data.input_ref || "Scan detail"}</h1>
          <div className="dd-meta">
            <span className="dd-pill dd-n">{TYPE_LABEL[type] || type}</span>
            <span className="dd-mut">{scanned}</span>
            <span className="dd-mut dd-mono">ID {shortId}</span>
          </div>
        </div>
        <div className="dd-actions">
  <button className="btn btn-secondary tg-btn" onClick={() => download("pdf")}>Download PDF</button>
  <button className="btn tg-btn dd-btn-ghost" onClick={() => download("json")}>JSON</button>
  <button className="btn tg-btn dd-btn-ghost" onClick={() => setConfirmDelete(true)}>Delete</button>
</div>
      </div>

      {/* Summary tiles */}
      <div className="dd-kpis">
        <div className="dd-card">
          <div className="dd-label">Risk score</div>
          <div className="dd-kpi-val" style={{ color: v.color }}>
            {risk}<span className="dd-kpi-of dd-mut">/100</span>
          </div>
        </div>
        <div className="dd-card">
          <div className="dd-label">Verdict</div>
          <div className="dd-kpi-badge"><span className={`dd-pill dd-pill-lg ${v.cls}`}>{v.label}</span></div>
        </div>
        <div className="dd-card" title="How closely the checks agree with each other">
          <div className="dd-label">Confidence</div>
          <div className="dd-kpi-val">{data.confidence ?? "?"}%</div>
          <div className="dd-bar"><i style={{ width: `${data.confidence ?? 0}%`, background: "#ffffff" }} /></div>
        </div>
        <div className="dd-card">
          <div className="dd-label">Findings</div>
          <div className="dd-kpi-val">{signals.length}</div>
          <div className="dd-label">{count("high")} high, {count("medium")} medium, {count("low")} low</div>
        </div>
      </div>

      {/* Main grid */}
      <div className="dd-grid">
        <div className="dd-col">
          {data.explanation && (
            <div className="dd-card">
              <h2 className="dd-title">Why this verdict</h2>
              <p className="dd-why">{data.explanation}</p>
            </div>
          )}

          <div className="dd-card">
            <h2 className="dd-title">What we found</h2>
            {signals.length === 0 ? (
              <div className="dd-mut">No warning signs were detected.</div>
            ) : (
              <div className="dd-scroll">
                <table className="dd-table">
                  <thead>
                    <tr>
                      <th style={{ width: 76 }}>Severity</th>
                      <th>Finding</th>
                      {hasSource && <th style={{ width: 56 }}>Source</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {signals.map((s, i) => {
                      const sev = SEV_ORDER[s.severity] !== undefined ? s.severity : "low";
                      return (
                        <tr key={i}>
                          <td><span className={`dd-pill ${SEV_CLASS[sev]}`}>{SEV_LABEL[sev]}</span></td>
                          <td>{s.label}</td>
                          {hasSource && <td className="dd-mut">{SRC_NAME[s.source] || "—"}</td>}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>

        <div className="dd-col">
          <div className="dd-card">
            <h2 className="dd-title">Risk score</h2>
            <Gauge score={risk} color={v.color} />
            <Scale score={risk} />
          </div>

          {parts.length > 0 && (
            <div className="dd-card">
              <h2 className="dd-title">How the score was built</h2>
              {parts.map((p) => (
                <div className="dd-build" key={p.source}>
                  <div className="dd-build-head">
                    <span>{SOURCE_LABEL[p.source] || p.source} <span className="dd-mut">{p.weight}%</span></span>
                    <strong style={{ color: scoreColor(p.score) }}>{p.score}</strong>
                  </div>
                  <div className="dd-bar"><i style={{ width: `${p.score}%`, background: scoreColor(p.score) }} /></div>
                </div>
              ))}
              <div className="dd-note dd-mut">
                The final score is the weighted average of the checks.
                {parts.length === 1 && " Only one check was available, so confidence is lower."}
                {floor && ` A critical red flag set a minimum score of ${floor.score}, which was applied here.`}
                {!floor && " A critical red flag sets a minimum of 65."}
              </div>
            </div>
          )}

          {email && (
            <div className="dd-card">
              <h2 className="dd-title">Sender checks</h2>
              <Kv label="From">{email.from}</Kv>
              <Kv label="Reply-To">{email.reply_to}</Kv>
              <div className="dd-pills">
                <AuthPill name="SPF" value={email.auth?.spf} />
                <AuthPill name="DKIM" value={email.auth?.dkim} />
                <AuthPill name="DMARC" value={email.auth?.dmarc} />
              </div>
            </div>
          )}

          {file && (
            <div className="dd-card">
              <h2 className="dd-title">File details</h2>
              <Kv label="Name">{file.name}</Kv>
              <Kv label="Real type">{file.kind_label}</Kv>
              <Kv label="Size">{formatBytes(file.size)}</Kv>
              <Kv label="SHA-256"><span className="dd-mono">{file.sha256}</span></Kv>
            </div>
          )}

          {type === "url" && details.host && (
            <div className="dd-card">
              <h2 className="dd-title">Link details</h2>
              <Kv label="Domain">{details.host}</Kv>
              <div className="dd-note dd-mut">The link was analysed without being opened.</div>
            </div>
          )}
        </div>
      </div>

      {/* Full-width tables */}
      {attachments.length > 0 && (
        <div className="dd-card dd-block">
          <h2 className="dd-title">Attachments ({attachments.length})</h2>
          <div className="dd-scroll">
            <table className="dd-table">
              <thead>
                <tr><th>File</th><th>Real type</th><th style={{ width: 80 }}>Size</th><th style={{ width: 64 }}>Score</th></tr>
              </thead>
              <tbody>
                {attachments.map((a, i) => (
                  <tr key={i}>
                    <td>{a.name}</td>
                    <td className="dd-mut">{a.kind}</td>
                    <td className="dd-mut">{formatBytes(a.size)}</td>
                    <td><ScorePill score={a.score} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {children.length > 0 && (
        <div className="dd-card dd-block">
          <h2 className="dd-title">Inside this archive ({children.length} files)</h2>
          <div className="dd-scroll">
            <table className="dd-table">
              <thead>
                <tr><th>File</th><th>Real type</th><th style={{ width: 80 }}>Size</th><th>Top finding</th><th style={{ width: 64 }}>Score</th></tr>
              </thead>
              <tbody>
                {children.map((c, i) => (
                  <tr key={i}>
                    <td className="dd-wrap">{c.name}</td>
                    <td className="dd-mut">{c.kind}</td>
                    <td className="dd-mut">{formatBytes(c.size)}</td>
                    <td className="dd-mut">{c.top?.[0] || "—"}</td>
                    <td><ScorePill score={c.score} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {links.length > 0 && (
        <div className="dd-card dd-block">
          <h2 className="dd-title">Links found ({links.length})</h2>
          <div className="dd-scroll">
            <table className="dd-table">
              <thead>
                <tr><th>Link</th><th style={{ width: 64 }}>Score</th></tr>
              </thead>
              <tbody>
                {links.map((l, i) => (
                  <tr key={i}>
                    <td className="dd-mono">{l.url}</td>
                    <td><ScorePill score={l.score} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Delete confirmation */}
      {confirmDelete && (
        <div className="tg-modal-backdrop" onClick={() => setConfirmDelete(false)}>
          <div className="tg-modal" onClick={(e) => e.stopPropagation()}>
            <div className="tg-modal-icon">
              <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M4 7h16M10 11v6M14 11v6M5 7l1 12a2 2 0 002 2h8a2 2 0 002-2l1-12M9 7V4h6v3" />
              </svg>
            </div>
            <h3 className="tg-modal-title">Delete this scan?</h3>
            <p className="tg-modal-text">This scan will be permanently removed. This can’t be undone.</p>
            <div className="tg-modal-actions">
              <button className="btn btn-secondary tg-btn" onClick={() => setConfirmDelete(false)}>Cancel</button>
              <button className="btn btn-danger tg-btn" onClick={deleteScan}>Delete</button> 
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default Detail;