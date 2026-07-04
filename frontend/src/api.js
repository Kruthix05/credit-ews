const API = import.meta.env.VITE_API_URL || "http://localhost:8000";

let token = localStorage.getItem("ews_token") || "";
export const getToken = () => token;
export function setToken(t) {
  token = t || "";
  if (t) localStorage.setItem("ews_token", t);
  else localStorage.removeItem("ews_token");
}

async function req(path) {
  const r = await fetch(API + path, { headers: { Authorization: `Bearer ${token}` } });
  if (r.status === 401) { setToken(""); throw new Error("unauthorized"); }
  if (!r.ok) throw new Error("request failed");
  return r.json();
}

export async function login(username, password) {
  const r = await fetch(API + "/api/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!r.ok) throw new Error("Invalid credentials");
  const d = await r.json();
  setToken(d.token);
  return d;
}

export const getPortfolio = () => req("/api/portfolio");
export const getAccounts = (flag = "all") => req("/api/accounts?flag=" + flag);
export const getAccount = (id) => req("/api/accounts/" + id);
export const getFairness = () => req("/api/fairness");
