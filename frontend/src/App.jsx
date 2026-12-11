import { useEffect } from "react";
import { BrowserRouter, Link, Route, Routes } from "react-router-dom";

import Home from "./pages/Home";
import Scan from "./pages/Scan";
import History from "./pages/History";
import Detail from "./pages/Detail";
import Stats from "./pages/Stats";
import Privacy from "./pages/Privacy";
import Downloads from "./pages/Downloads";
import AuthProvider from "./auth/AuthProvider";
import { useAuth } from "./auth/AuthContext";

import "bootstrap/dist/css/bootstrap.min.css";
import "./App.css";

function Shell() {
  const { user, ready, openSignIn, logout } = useAuth();

  useEffect(() => {
    fetch("/api/v1/csrf/");
  }, []);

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
            <Link className="nav-link" to="/downloads">Downloads</Link>
            <Link className="nav-link" to="/stats">Stats</Link>
            {ready && (user ? (
              <div className="tg-nav-user">
                <span className="tg-nav-email" title={user.email}>{user.email}</span>
                <button className="tg-nav-btn" onClick={logout}>Sign out</button>
              </div>
            ) : (
              <button className="tg-nav-btn tg-nav-btn-primary" onClick={() => openSignIn()}>Sign in</button>
            ))}
          </div>
        </nav>

        <div className="container py-4 tg-main">
          {/* key: when someone signs in or out, pages reload so they never show the previous person's data */}
          <Routes key={user ? `user-${user.id}` : "guest"}>
            <Route path="/" element={<Home />} />
            <Route path="/scan" element={<Scan />} />
            <Route path="/history" element={<History />} />
            <Route path="/downloads" element={<Downloads />} />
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

function App() {
  return (
    <AuthProvider>
      <Shell />
    </AuthProvider>
  );
}

export default App;