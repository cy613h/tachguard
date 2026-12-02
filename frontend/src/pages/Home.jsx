import { Link } from "react-router-dom";

function Home() {
  return (
    <div className="tg-hero">
      <div className="tg-logo-wrap">
        <div className="tg-ring"></div>
        <div className="tg-ring tg-ring-delayed"></div>
        <img src="/logo.png" alt="TachGuard" className="tg-logo" />
      </div>

      <h1 className="tg-heading">Stay Alert. Stay Secure.</h1>
      <p className="tg-subtext">
        AI-powered phishing detection for URLs, files, and emails.
        Scan anything. Trust nothing.
      </p>

      <div className="tg-button-row">
        <Link className="btn btn-primary tg-btn" to="/scan">⚡ Start Scanning</Link>
        <Link className="btn btn-secondary tg-btn" to="/stats">📊 View Stats</Link>
      </div>

      <div className="tg-grid">
        <div className="tg-card">
          <div className="tg-icon tg-icon-1">🔗</div>
          <div className="tg-card-title">URL Scanner</div>
          <div className="tg-card-text">
            Paste any link and get an instant phishing verdict with signals.
          </div>
        </div>

        <div className="tg-card">
          <div className="tg-icon tg-icon-2">📎</div>
          <div className="tg-card-title">File Scanner</div>
          <div className="tg-card-text">
            Upload any file or folder. PDFs, ZIPs, EXEs — all scanned safely.
          </div>
        </div>

        <div className="tg-card">
          <div className="tg-icon tg-icon-3">📧</div>
          <div className="tg-card-title">Email Scanner</div>
          <div className="tg-card-text">
            Full email analysis from headers to footer. SPF, DKIM, DMARC.
          </div>
        </div>
      </div>
    </div>
  );
}

export default Home;