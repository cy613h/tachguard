export function getCookie(name) {
  const v = document.cookie.match("(^|;)\\s*" + name + "\\s*=\\s*([^;]+)");
  return v ? v.pop() : "";
}

// Makes sure the browser has a CSRF cookie before we POST (login/signup need it)
export async function ensureCsrf() {
  if (!getCookie("csrftoken")) await fetch("/api/v1/csrf/");
}

export async function postJson(url, body) {
  await ensureCsrf();
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-CSRFToken": getCookie("csrftoken") },
    body: JSON.stringify(body ?? {}),
  });
  let data = {};
  try { data = await res.json(); } catch { /* empty body */ }
  return { ok: res.ok, status: res.status, data };
}
