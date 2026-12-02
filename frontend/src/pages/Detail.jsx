import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

const riskColor = (r) => (r >= 60 ? "#f85149" : r >= 30 ? "#d29922" : "#3fb950");

function MetaCell({ label, value }) {
  return (
    <div className="tg-meta-cell">
      <div className="tg-meta-label">{label}</div>
      <div className="tg-meta-value">{value || "—"}</div>
    </div>
  );
}

function Detail() {
  const { id: scanId } = useParams();

  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);
  const [barWidth, setBarWidth] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setData(null);
    setFailed(false);

    fetch(`/api/v1/scan/${scanId}/`)
      .then((r) => r.json())
      .then((d) => {
        if (cancelled) return;
        setData(d);
        setBarWidth(0);
        // Small delay so the risk bar animates in
        setTimeout(() => !cancelled && setBarWidth(d.risk_score ?? 0), 100);
      })
      .catch(() => !cancelled && setFailed(true));

    return () => { cancelled = true; };
  }, [scanId]);

  const backLink = (
    <Link to="/history" className="tg-back">← Back to History</Link>
  );

  // Error state
  if (failed) {
    return (
      <div className="tg-detail">
        {backLink}
        <div className="tg-detail-state tg-state-error">Failed to load scan details.</div>
      </div>
    );
  }

  // Loading state
  if (!data) {
    return (
      <div className="tg-detail">
        {backLink}
        <div className="tg-detail-state">
          <div className="spinner-border text-light" role="status"></div>
          <div className="tg-muted mt-2">Loading scan details...</div>
        </div>
      </div>
    );
  }

  const risk = data.risk_score;
  const verdict = data.verdict || "unknown";
  const signals = data.signals || [];
  const scanned = data.scanned_at ? new Date(data.scanned_at).toLocaleString() : "—";

  return (
    <div className="tg-detail">
      {backLink}

      {/* Header: target + score */}
      <div className="tg-detail-head">
        <div className="tg-detail-target">
          <h1 className="tg-page-title">{data.input_ref || "Scan Detail"}</h1>
          <div className="tg-muted">{scanned}</div>
        </div>

        <div className="tg-detail-score">
          <div className="tg-score-big" style={{ color: riskColor(risk) }}>
            {`${risk ?? "?"}/100`}
          </div>
          <span className={`tg-badge tg-badge-${verdict}`}>
            {verdict.charAt(0).toUpperCase() + verdict.slice(1)}
          </span>
        </div>
      </div>

      {/* Risk bar */}
      <div className="tg-bar-track tg-bar-lg">
        <div
          className="tg-bar-fill"
          style={{ width: barWidth + "%", background: riskColor(risk) }}
        />
      </div>

      {/* AI explanation */}
      {data.explanation && (
        <div className="tg-panel">
          <div className="tg-panel-title">AI Explanation</div>
          <div className="tg-explain">{data.explanation}</div>
        </div>
      )}

      {/* Signals */}
      <div className="tg-panel">
        <div className="tg-panel-title">Detected Signals</div>
        {signals.length === 0 ? (
          <span className="tg-muted">No signals detected.</span>
        ) : (
          signals.map((s, i) => (
            <div key={i} className="tg-signal">
              <span className={`tg-sev tg-sev-${s.severity}`}>{s.severity.toUpperCase()}</span>
              <span>{s.label}</span>
            </div>
          ))
        )}
      </div>

      {/* Metadata */}
      <div className="tg-panel">
        <div className="tg-panel-title">Scan Metadata</div>
        <div className="tg-meta-grid">
          <MetaCell label="Scan ID" value={data.id || scanId} />
          <MetaCell label="Type" value={data.scan_type?.toUpperCase()} />
          <MetaCell label="Verdict" value={verdict} />
          <MetaCell label="Risk Score" value={`${risk ?? "?"}/100`} />
          <MetaCell label="Confidence" value={data.confidence != null ? `${data.confidence}%` : null} />
          <MetaCell label="Scanned" value={scanned} />
        </div>
      </div>
    </div>
  );
}

export default Detail;