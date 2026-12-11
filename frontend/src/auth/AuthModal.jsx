import { useEffect, useId, useRef, useState } from "react";
import PrivacyBody from "../pages/PrivacyBody";

/* ---------- small pieces ---------- */

// The TachGuard shield and keyhole, drawn to match the logo
function ShieldMark() {
  return (
    <svg className="acct-shield" viewBox="0 0 120 140" aria-hidden="true">
      <path d="M60 4 108 20v46c0 32-20 54-48 70C32 120 12 98 12 66V20z" fill="#10295d" stroke="#5c75d6" strokeWidth="2" />
      <path d="M60 22 94 33v32c0 22-14 38-34 50C40 103 26 87 26 65V33z" fill="#515051" />
      <circle cx="60" cy="62" r="9" fill="#fff" />
      <path d="M56.5 66h7l2.5 24h-12z" fill="#fff" />
      <ellipse className="acct-orbit" cx="60" cy="72" rx="64" ry="20" transform="rotate(-24 60 72)" fill="none" stroke="#9db0ff" strokeWidth="2" strokeLinecap="round" strokeDasharray="150 400" />
    </svg>
  );
}

const stroke = { fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round", strokeLinejoin: "round" };

const MailIcon = () => (
  <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" {...stroke}>
    <rect x="3" y="5" width="18" height="14" rx="3" /><path d="m4 8 8 6 8-6" />
  </svg>
);
const LockIcon = () => (
  <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" {...stroke}>
    <rect x="5" y="11" width="14" height="9" rx="3" /><path d="M8 11V8a4 4 0 0 1 8 0v3" />
  </svg>
);
const EyeIcon = ({ off }) => (
  <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" {...stroke}>
    <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z" /><circle cx="12" cy="12" r="3" />
    {off && <path d="m4 4 16 16" />}
  </svg>
);
const CheckIcon = () => (
  <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" {...stroke} strokeWidth="2.4">
    <path d="m5 12.5 4.5 4.5L19 7.5" />
  </svg>
);
const BackIcon = () => (
  <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" {...stroke} strokeWidth="2.2">
    <path d="m15 5-7 7 7 7" />
  </svg>
);
const CloseIcon = () => (
  <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" {...stroke} strokeWidth="2.2">
    <path d="M6 6l12 12M18 6 6 18" />
  </svg>
);

// A quick hint while typing. The server is still the one that decides what is accepted.
function strength(pw) {
  if (!pw) return { level: 0, label: "" };
  const kinds = [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z0-9]/].filter((r) => r.test(pw)).length;
  if (pw.length < 8) return { level: 1, label: "Too short" };
  if (pw.length >= 12 && kinds >= 3) return { level: 3, label: "Strong" };
  return { level: 2, label: "Fair" };
}

/* ---------- the dialog ---------- */

function AuthModal({ reason, onSubmit, onClose }) {
  const [mode, setMode] = useState("signup");     // signup | login
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [view, setView] = useState("form");        // form | privacy
  const [agreed, setAgreed] = useState(false);     // "I have read the Privacy Policy" (sign-up only)

  const emailRef = useRef(null);
  const agreeRef = useRef(null);
  const backRef = useRef(null);
  const viewRef = useRef("form");
  const seenPolicy = useRef(false);
  const closeRef = useRef(onClose);
  const ids = useId();
  const titleId = `${ids}-title`;
  const errorId = `${ids}-error`;

  useEffect(() => {
    closeRef.current = onClose;
    viewRef.current = view;
  });

  // Keep keyboard focus somewhere sensible when the panel swaps between the form and the policy
  useEffect(() => {
    if (view === "privacy") {
      seenPolicy.current = true;
      backRef.current?.focus();
    } else if (seenPolicy.current) {
      agreeRef.current?.focus();
    }
  }, [view]);

  // Focus the email box once, close on Escape, and stop the page behind from scrolling
  useEffect(() => {
    emailRef.current?.focus();
    // Escape goes back from the policy first, and closes the dialog from the form
    const onKey = (e) => {
      if (e.key !== "Escape") return;
      if (viewRef.current === "privacy") setView("form");
      else closeRef.current();
    };
    window.addEventListener("keydown", onKey);
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = previous;
    };
  }, []);

  function switchMode(next) {
    setMode(next);
    setError("");
    emailRef.current?.focus();
  }

  async function submit(e) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    const message = await onSubmit(mode, email, password);
    if (message) {          // on success the provider closes the dialog
      setError(message);
      setBusy(false);
    }
  }

  const signup = mode === "signup";
  const meter = strength(password);
  const canSubmit = email && password && (!signup || agreed);

  return (
    <div className="acct-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="acct-dialog" role="dialog" aria-modal="true" aria-labelledby={titleId} data-busy={busy}>
        {/* Brand panel */}
        <aside className="acct-aside">
          <div className="acct-scene" aria-hidden="true">
            <span className="acct-ring acct-ring-1" />
            <span className="acct-ring acct-ring-2" />
            <span className="acct-ring acct-ring-3" />
            <ShieldMark />
          </div>
          <div className="acct-aside-copy">
            <p className="acct-aside-title">
              {signup ? "Keep a copy of every report" : "Good to see you again"}
            </p>
            <ul className="acct-points">
              <li><CheckIcon /> Scanning stays free. An account is only for downloads.</li>
              <li><CheckIcon /> Reports download as PDF or JSON.</li>
              <li><CheckIcon /> Your scans are private to you.</li>
            </ul>
          </div>
        </aside>

        {view === "privacy" ? (
          /* Privacy Policy, shown inside the dialog */
          <section className="acct-main acct-policy">
            <div className="acct-policy-head">
              <button type="button" className="acct-back" ref={backRef} onClick={() => setView("form")}>
                <BackIcon /> Back
              </button>
              <h2 className="acct-policy-title" id={titleId}>Privacy Policy</h2>
            </div>
            <div className="acct-policy-scroll" tabIndex={0}>
              <div className="pp pp-light">
                <PrivacyBody />
              </div>
            </div>
            <div className="acct-policy-foot">
              <button
                type="button" className="acct-submit"
                onClick={() => { setAgreed(true); setView("form"); }}
              >
                I have read this
              </button>
            </div>
          </section>
        ) : (
        /* Form panel */
        <section className="acct-main">
          <button type="button" className="acct-close" onClick={onClose} aria-label="Close">
            <CloseIcon />
          </button>

          <h2 className="acct-title" id={titleId}>{signup ? "Create your account" : "Sign in"}</h2>
          <p className="acct-lede">
            {reason || (signup ? "Sign up to download your scan reports." : "Sign in to download your scan reports.")}
          </p>

          <form onSubmit={submit} noValidate>
            <div className="acct-field">
              <label htmlFor={`${ids}-email`}>Email</label>
              <div className="acct-control">
                <span className="acct-icon"><MailIcon /></span>
                <input
                  id={`${ids}-email`} ref={emailRef} type="email" autoComplete="email"
                  placeholder="you@example.com" value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  aria-invalid={!!error} aria-describedby={error ? errorId : undefined}
                />
              </div>
            </div>

            <div className="acct-field">
              <label htmlFor={`${ids}-password`}>Password</label>
              <div className="acct-control">
                <span className="acct-icon"><LockIcon /></span>
                <input
                  id={`${ids}-password`} type={showPassword ? "text" : "password"}
                  autoComplete={signup ? "new-password" : "current-password"}
                  placeholder={signup ? "At least 8 characters" : "Your password"} value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  aria-invalid={!!error} aria-describedby={error ? errorId : undefined}
                />
                <button
                  type="button" className="acct-reveal" aria-pressed={showPassword}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  onClick={() => setShowPassword((v) => !v)}
                >
                  <EyeIcon off={showPassword} />
                </button>
              </div>

              {signup && (
                <div className="acct-meter" data-level={meter.level}>
                  <div className="acct-meter-bars" aria-hidden="true"><i /><i /><i /></div>
                  <span aria-live="polite">{meter.label || "Common passwords are not accepted"}</span>
                </div>
              )}
            </div>

            {signup && (
              <label className="acct-agree">
                <input
                  type="checkbox" ref={agreeRef} checked={agreed}
                  onChange={(e) => setAgreed(e.target.checked)}
                />
                <span>
                  I have read the{" "}
                  <button type="button" className="acct-link" onClick={() => setView("privacy")}>
                    Privacy Policy
                  </button>
                  , including what is kept when I sign up and download.
                </span>
              </label>
            )}

            {error && <div className="acct-error" id={errorId} role="alert">{error}</div>}

            <button type="submit" className="acct-submit" disabled={busy || !canSubmit}>
              {busy && <span className="acct-spinner" aria-hidden="true" />}
              {busy ? (signup ? "Creating account…" : "Signing in…") : signup ? "Create account" : "Sign in"}
            </button>
          </form>

          <p className="acct-switch">
            {signup ? "Already have an account?" : "New to TachGuard?"}{" "}
            <button type="button" className="acct-link" onClick={() => switchMode(signup ? "login" : "signup")}>
              {signup ? "Sign in" : "Create an account"}
            </button>
          </p>
          <p className="acct-fine">
            {signup && " Scans from this browser are added to your account."}
          </p>
        </section>
        )}
      </div>
    </div>
  );
}

export default AuthModal;