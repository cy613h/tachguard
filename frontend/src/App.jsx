import { BrowserRouter, Link, Route, Routes } from "react-router-dom";

import Home from "./pages/Home";
import Scan from "./pages/Scan";
import History from "./pages/History";
import Detail from "./pages/Detail";
import Stats from "./pages/Stats";
import Privacy from "./pages/Privacy";

import "bootstrap/dist/css/bootstrap.min.css";
import "./App.css";

function App() {
  return (
    <BrowserRouter>
      <div className="tg-app">
        <nav className="navbar navbar-expand tg-navbar sticky-top px-3 py-1">
          <Link className="navbar-brand py-0 me-0" to="/">
            <img src="/logo.png" alt="TachGuard" height="32" />
          </Link>
          <div className="navbar-nav ms-auto">
            <Link className="nav-link" to="/">Home</Link>
            <Link className="nav-link" to="/scan">Scan</Link>
            <Link className="nav-link" to="/history">History</Link>
            <Link className="nav-link" to="/stats">Stats</Link>
            <Link className="nav-link" to="/privacy">Privacy</Link>
          </div>
        </nav>

        <div className="container py-4 tg-main">
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/scan" element={<Scan />} />
            <Route path="/history" element={<History />} />
            <Route path="/scan/detail/:id" element={<Detail />} />
            <Route path="/stats" element={<Stats />} />
            <Route path="/privacy" element={<Privacy />} />
          </Routes>
        </div>

        <footer className="tg-footer">
  <div className="tg-footer-inner">
    <div className="tg-footer-brand">
      <strong>TachGuard AI</strong>
      <span>Stay Alert. Stay Secure.</span>
      <p>AI-powered phishing detection for URLs, files, and emails.</p>
    </div>

    <div className="tg-footer-cols">
      <div className="tg-footer-col">
        <h6>Pages</h6>
        <Link to="/">Home</Link>
        <Link to="/scan">Scan</Link>
        <Link to="/history">History</Link>
        <Link to="/stats">Stats</Link>
      </div>

      <div className="tg-footer-col">
        <h6>Legal</h6>
        <Link to="/privacy">Privacy Policy</Link>
      </div>
    </div>
  </div>

  <div className="tg-footer-bottom">
    <span>© 2026 TachGuard AI. All rights reserved.</span>
    <span>Results are AI-based risk assessments. Always verify before acting.</span>
  </div>
</footer>
      </div>
    </BrowserRouter>
  );
}

export default App;