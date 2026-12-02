import { useEffect, useState } from "react";

function TypeRow({ label, count = 0, total, color }) {
  const pct = total > 0 ? Math.round((count / total) * 100) : 0;

  return (
    <div className="tg-type-row">
      <div className="tg-type-head">
        <span>{label}</span>
        <span className="tg-muted">{count} ({pct}%)</span>
      </div>
      <div className="tg-bar-track">
        <div className="tg-bar-fill" style={{ width: `${pct}%`, background: color }} />
      </div>
    </div>
  );
}

function Stats() {
  const [data, setData] = useState(null);

  useEffect(() => {
    fetch("/api/v1/stats/")
      .then((r) => r.json())
      .then(setData)
      .catch(() => {});
  }, []);

  // Show "—" until the data has loaded
  const show = (v) => (data ? v ?? 0 : "—");
  const bt = data?.by_type || {};

  return (
    <div className="tg-stats">
      <h1 className="tg-page-title">Stats</h1>
      <p className="tg-page-sub">TachGuard performance.</p>

      {/* Metric cards */}
      <div className="tg-metrics">
        <div className="tg-metric">
          <div className="tg-metric-value tg-total">{show(data?.total_scans)}</div>
          <div className="tg-muted">Total scans</div>
        </div>

        <div className="tg-metric">
          <div className="tg-metric-value tg-phishing">{show(data?.phishing_caught)}</div>
          <div className="tg-muted">Phishing caught</div>
        </div>

        <div className="tg-metric">
          <div className="tg-metric-value tg-suspicious">{show(data?.suspicious)}</div>
          <div className="tg-muted">Suspicious</div>
        </div>

        <div className="tg-metric">
          <div className="tg-metric-value tg-safe">{show(data?.safe)}</div>
          <div className="tg-muted">Safe</div>
        </div>
      </div>

      {/* Scans by type */}
      <div className="tg-stats-narrow">
        <div className="tg-panel">
          <div className="tg-panel-title text-center">Scans by type</div>
          <div className="tg-type-list">
            <TypeRow label="🔗 URL" count={bt.url} total={data?.total_scans} color="#ffffff" />
            <TypeRow label="📎 File" count={bt.file} total={data?.total_scans} color="#9aa5d8" />
            <TypeRow label="📧 Email" count={bt.email} total={data?.total_scans} color="#6b7bc4" />
          </div>
        </div>

        {/* Model info (only if the API returns it) */}
        {data?.model && (
          <div className="tg-panel">
            <div className="tg-panel-title text-center">Model</div>
            <div className="tg-model-list">
              <div className="tg-model-row">
                <span className="tg-muted">Engine</span>
                <span className="tg-model-value">{data.model.engine}</span>
              </div>
              <div className="tg-model-row">
                <span className="tg-muted">Model</span>
                <span className="tg-model-value">{data.model.name}</span>
              </div>
              <div className="tg-model-row">
                <span className="tg-muted">Type</span>
                <span className="tg-model-value">{data.model.type}</span>
              </div>
              <div className="tg-model-row">
                <span className="tg-muted">Mode</span>
                <span className="tg-model-value">{data.model.mode}</span>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default Stats;