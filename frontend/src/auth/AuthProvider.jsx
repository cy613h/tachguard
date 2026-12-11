import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { postJson } from "../api";
import { AuthContext } from "./AuthContext";
import AuthModal from "./AuthModal";

function filenameFrom(res, fallback) {
  const m = /filename="?([^";]+)"?/i.exec(res.headers.get("Content-Disposition") || "");
  return m ? m[1] : fallback;
}

function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default function AuthProvider({ children }) {
  const [user, setUserState] = useState(null);
  const [ready, setReady] = useState(false);
  const [modal, setModal] = useState(null);      // null, or { reason }
  const userRef = useRef(null);                  // latest user, for use inside async handlers
  const pending = useRef(null);                  // resolves the promise returned by openSignIn

  const setUser = useCallback((u) => {
    userRef.current = u;
    setUserState(u);
  }, []);

  // Who is signed in? (This call also gives the browser its CSRF cookie.)
  useEffect(() => {
    fetch("/api/v1/auth/me/")
      .then((r) => r.json())
      .then((d) => setUser(d.user))
      .catch(() => {})
      .finally(() => setReady(true));
  }, [setUser]);

  const finish = useCallback((signedIn) => {
    setModal(null);
    pending.current?.(signedIn);
    pending.current = null;
  }, []);

  const openSignIn = useCallback((reason = "") => {
    if (userRef.current) return Promise.resolve(true);
    pending.current?.(false);                    // a window was already open; replace it
    return new Promise((resolve) => {
      pending.current = resolve;
      setModal({ reason });
    });
  }, []);

  const authenticate = useCallback(async (mode, email, password) => {
    const { ok, data } = await postJson(`/api/v1/auth/${mode}/`, { email, password });
    if (!ok) return data.detail || "Something went wrong. Please try again.";
    setUser(data.user);
    finish(true);
    return null;
  }, [setUser, finish]);

  const logout = useCallback(async () => {
    await postJson("/api/v1/auth/logout/");
    setUser(null);
  }, [setUser]);

  // Download a report. Signed-out visitors are asked to sign in first, then the download continues.
  const download = useCallback(async (scanId, format) => {
    for (let attempt = 0; attempt < 2; attempt++) {
      if (!userRef.current) {
        const signedIn = await openSignIn("Sign in to download your report");
        if (!signedIn) return false;
      }
      const res = await fetch(`/api/v1/scan/${scanId}/export/?format=${format}`);
      if (res.status === 401) {          // the session ran out; ask again
        setUser(null);
        continue;
      }
      if (!res.ok) throw new Error(res.status === 404 ? "This scan was not found." : "The server could not create the report.");
      saveBlob(await res.blob(), filenameFrom(res, `tachguard-report.${format}`));
      return true;
    }
    return false;
  }, [openSignIn, setUser]);

  const value = useMemo(
    () => ({ user, ready, openSignIn, download, logout }),
    [user, ready, openSignIn, download, logout]
  );

  return (
    <AuthContext.Provider value={value}>
      {children}
      {modal && (
        <AuthModal reason={modal.reason} onSubmit={authenticate} onClose={() => finish(false)} />
      )}
    </AuthContext.Provider>
  );
}
