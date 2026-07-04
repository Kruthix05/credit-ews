import React, { useEffect, useState } from "react";
import { LineChart, Line, XAxis, YAxis, ReferenceLine, ResponsiveContainer, Tooltip } from "recharts";
import { login, getToken, setToken, getPortfolio, getAccounts, getAccount, getFairness } from "./api.js";

const C = {
  bg: "#0B0F17", panel: "#111826", panelHi: "#161F30", line: "#212C3F", lineSoft: "#1A2333",
  text: "#E2E8F2", dim: "#8B97AC", faint: "#5B6A80",
  escalate: "#FF3B54", act: "#FF8A3D", watch: "#FFC53D", monitor: "#35B37E", accent: "#6C8BFF",
};
const UI = '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, system-ui, sans-serif';
const MONO = 'ui-monospace, "SF Mono", SFMono-Regular, Menlo, Consolas, monospace';

const BAND = {
  escalate: { c: C.escalate, label: "Escalate" },
  act: { c: C.act, label: "Act" },
  watch: { c: C.watch, label: "Watch" },
  monitor: { c: C.monitor, label: "Monitor" },
};
const money = (n) => "₹" + Number(n).toLocaleString("en-IN");
const pct = (n) => (n * 100).toFixed(0) + "%";

export default function App() {
  const [authed, setAuthed] = useState(!!getToken());
  if (!authed) return <Login onDone={() => setAuthed(true)} />;
  return <Dashboard onLogout={() => { setToken(""); setAuthed(false); }} />;
}

function Login({ onDone }) {
  const [u, setU] = useState("analyst");
  const [p, setP] = useState("risk123");
  const [err, setErr] = useState("");
  const go = async () => { try { await login(u, p); onDone(); } catch { setErr("Invalid credentials"); } };
  return (
    <div style={{ minHeight: "100vh", background: C.bg, display: "grid", placeItems: "center", fontFamily: UI }}>
      <div style={{ width: 340, background: C.panel, border: `1px solid ${C.line}`, borderRadius: 12, padding: 28 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 6 }}>
          <div style={{ width: 30, height: 30, borderRadius: 8, background: `linear-gradient(135deg,${C.escalate},${C.accent})` }} />
          <div style={{ fontSize: 17, fontWeight: 800, color: C.text }}>Sentinel</div>
        </div>
        <div style={{ fontSize: 11, color: C.faint, letterSpacing: 1.2, fontFamily: MONO, marginBottom: 22 }}>CREDIT EARLY-WARNING</div>
        <Field label="Username" value={u} onChange={setU} />
        <Field label="Password" value={p} onChange={setP} type="password" onEnter={go} />
        {err && <div style={{ color: C.escalate, fontSize: 12, fontFamily: MONO, marginBottom: 10 }}>{err}</div>}
        <button onClick={go} style={{ width: "100%", padding: "10px", borderRadius: 8, border: "none", background: C.accent, color: "#0B0F17", fontWeight: 700, fontSize: 13, cursor: "pointer" }}>Sign in</button>
        <div style={{ fontSize: 10.5, color: C.faint, fontFamily: MONO, marginTop: 14, textAlign: "center" }}>demo: analyst / risk123</div>
      </div>
    </div>
  );
}
function Field({ label, value, onChange, type, onEnter }) {
  return (
    <div style={{ marginBottom: 14 }}>
      <div style={{ fontSize: 10.5, color: C.dim, letterSpacing: 0.8, marginBottom: 5, textTransform: "uppercase" }}>{label}</div>
      <input type={type || "text"} value={value} onChange={(e) => onChange(e.target.value)}
        onKeyDown={(e) => e.key === "Enter" && onEnter && onEnter()}
        style={{ width: "100%", padding: "9px 10px", borderRadius: 7, border: `1px solid ${C.line}`, background: C.bg, color: C.text, fontFamily: MONO, fontSize: 13, boxSizing: "border-box" }} />
    </div>
  );
}

function Dashboard({ onLogout }) {
  const [tab, setTab] = useState("monitor");
  const [portfolio, setPortfolio] = useState(null);
  const [accounts, setAccounts] = useState([]);
  const [filter, setFilter] = useState("all");
  const [selected, setSelected] = useState(null);
  const [detail, setDetail] = useState(null);
  const [fairness, setFairness] = useState(null);

  useEffect(() => { getPortfolio().then(setPortfolio).catch(() => {}); }, []);
  useEffect(() => { getAccounts(filter).then((a) => { setAccounts(a); if (a[0]) setSelected(a[0].account_id); }).catch(() => {}); }, [filter]);
  useEffect(() => { if (selected != null) getAccount(selected).then(setDetail).catch(() => {}); }, [selected]);
  useEffect(() => { if (tab === "fairness" && !fairness) getFairness().then(setFairness).catch(() => {}); }, [tab, fairness]);

  return (
    <div style={{ minHeight: "100vh", background: C.bg, fontFamily: UI, color: C.text }}>
      <style>{`
        .s::-webkit-scrollbar{width:8px}.s::-webkit-scrollbar-thumb{background:${C.line};border-radius:8px}
        .row{cursor:pointer;transition:background .1s}.row:hover{background:${C.panelHi}}
        .row.sel{background:${C.accent}18;box-shadow:inset 3px 0 0 ${C.accent}}
        .chip{font-family:${MONO};font-size:11px;font-weight:700;padding:5px 11px;border-radius:7px;border:1px solid ${C.line};background:${C.panelHi};color:${C.dim};cursor:pointer}
        .chip.on{color:#0B0F17}
      `}</style>

      {/* header + KPIs */}
      <div style={{ display: "flex", alignItems: "center", gap: 18, padding: "12px 18px", borderBottom: `1px solid ${C.line}`, background: C.panel, flexWrap: "wrap" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <div style={{ width: 26, height: 26, borderRadius: 7, background: `linear-gradient(135deg,${C.escalate},${C.accent})` }} />
          <div>
            <div style={{ fontSize: 15, fontWeight: 800 }}>Sentinel</div>
            <div style={{ fontSize: 9, color: C.faint, letterSpacing: 1.4, fontFamily: MONO }}>CREDIT EARLY-WARNING</div>
          </div>
        </div>
        {portfolio && (
          <div style={{ display: "flex", gap: 22, marginLeft: 8, flexWrap: "wrap" }}>
            <Kpi label="Accounts monitored" value={portfolio.total_accounts.toLocaleString("en-IN")} />
            <Kpi label="Flagged" value={portfolio.flagged} color={C.act} />
            <Kpi label="Escalations" value={portfolio.bands.escalate} color={C.escalate} />
            <Kpi label="Money at risk" value={money(portfolio.money_at_risk)} color={C.escalate} mono />
            <Kpi label="Model AUC" value={portfolio.model_auc} color={C.accent} mono />
          </div>
        )}
        <div style={{ marginLeft: "auto", display: "flex", gap: 8, alignItems: "center" }}>
          <Tab id="monitor" tab={tab} setTab={setTab}>Monitoring</Tab>
          <Tab id="fairness" tab={tab} setTab={setTab}>Fairness</Tab>
          <button className="chip" onClick={onLogout}>Log out</button>
        </div>
      </div>

      {tab === "monitor" ? (
        <div style={{ display: "grid", gridTemplateColumns: "minmax(0,1fr) 420px", gap: 12, padding: 12 }}>
          {/* watchlist */}
          <div style={{ background: C.panel, border: `1px solid ${C.line}`, borderRadius: 10, display: "flex", flexDirection: "column", minHeight: 0 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8, padding: "10px 14px", borderBottom: `1px solid ${C.lineSoft}` }}>
              <span style={{ fontSize: 11, fontWeight: 700, letterSpacing: 1.2, color: C.dim, textTransform: "uppercase", marginRight: 4 }}>Watchlist</span>
              {["all", "escalate", "act", "watch"].map((f) => (
                <span key={f} className={`chip ${filter === f ? "on" : ""}`} onClick={() => setFilter(f)}
                  style={filter === f ? { background: f === "all" ? C.accent : BAND[f].c, borderColor: "transparent" } : {}}>
                  {f === "all" ? "All" : BAND[f].label}
                </span>
              ))}
              <span style={{ marginLeft: "auto", fontFamily: MONO, fontSize: 10.5, color: C.faint }}>{accounts.length} accounts</span>
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "84px 60px 1fr 70px 66px", gap: 0, padding: "6px 14px", fontFamily: MONO, fontSize: 9.5, color: C.faint, borderBottom: `1px solid ${C.lineSoft}`, letterSpacing: 0.5 }}>
              <span>ACCOUNT</span><span>RISK</span><span>TOP DRIVER</span><span style={{ textAlign: "right" }}>DPD</span><span style={{ textAlign: "right" }}>OUTCOME</span>
            </div>
            <div className="s" style={{ overflowY: "auto" }}>
              {accounts.map((a) => (
                <div key={a.account_id} className={`row ${selected === a.account_id ? "sel" : ""}`} onClick={() => setSelected(a.account_id)}
                  style={{ display: "grid", gridTemplateColumns: "84px 60px 1fr 70px 66px", alignItems: "center", padding: "9px 14px", borderBottom: `1px solid ${C.lineSoft}` }}>
                  <span style={{ fontFamily: MONO, fontSize: 12, fontWeight: 600 }}>#{a.account_id}</span>
                  <span style={{ display: "flex", alignItems: "center", gap: 6 }}>
                    <span style={{ width: 7, height: 7, borderRadius: "50%", background: BAND[a.band].c }} />
                    <span style={{ fontFamily: MONO, fontSize: 12, fontWeight: 700, color: BAND[a.band].c }}>{a.score.toFixed(2)}</span>
                  </span>
                  <span style={{ fontSize: 12, color: C.dim, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{a.top_reason}</span>
                  <span style={{ fontFamily: MONO, fontSize: 11.5, textAlign: "right", color: a.dpd > 5 ? C.act : C.dim }}>{a.dpd}</span>
                  <span style={{ textAlign: "right", fontFamily: MONO, fontSize: 10 }}>
                    {a.actual ? <span style={{ color: C.escalate }}>DEFAULT</span> : <span style={{ color: C.faint }}>ok</span>}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* detail */}
          <Detail detail={detail} />
        </div>
      ) : (
        <Fairness data={fairness} />
      )}
    </div>
  );
}

function Detail({ detail }) {
  if (!detail) return <div style={{ background: C.panel, border: `1px solid ${C.line}`, borderRadius: 10, padding: 20, color: C.faint }}>Select an account.</div>;
  const b = BAND[detail.band];
  const maxImpact = Math.max(...detail.why_trail.map((w) => Math.abs(w.impact)), 0.001);
  const cf = detail.counterfactual;
  return (
    <div className="s" style={{ background: C.panel, border: `1px solid ${C.line}`, borderRadius: 10, padding: 16, overflowY: "auto", maxHeight: "calc(100vh - 96px)" }}>
      {/* header */}
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 14 }}>
        <div>
          <div style={{ fontFamily: MONO, fontSize: 15, fontWeight: 700 }}>#{detail.account_id}</div>
          <div style={{ fontSize: 11, color: C.faint, fontFamily: MONO }}>Group {detail.group} · {detail.actual ? "true default in 90d" : "performing"}</div>
        </div>
        <div style={{ textAlign: "right" }}>
          <div style={{ fontFamily: MONO, fontSize: 30, fontWeight: 800, color: b.c, lineHeight: 1 }}>{detail.score.toFixed(2)}</div>
          <div style={{ display: "inline-block", marginTop: 5, fontFamily: MONO, fontSize: 10, fontWeight: 700, color: "#0B0F17", background: b.c, padding: "2px 8px", borderRadius: 5 }}>{b.label.toUpperCase()}</div>
        </div>
      </div>

      {/* action */}
      <div style={{ background: b.c + "18", border: `1px solid ${b.c}55`, borderRadius: 8, padding: "10px 12px", marginBottom: 16 }}>
        <div style={{ fontSize: 9.5, color: C.dim, letterSpacing: 1, textTransform: "uppercase", marginBottom: 3 }}>Recommended action</div>
        <div style={{ fontSize: 13, fontWeight: 600, color: b.c }}>{detail.action}</div>
      </div>

      {/* risk history */}
      <SectionTitle>Risk trajectory (12 months)</SectionTitle>
      <div style={{ height: 130, marginBottom: 18 }}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={detail.history} margin={{ top: 6, right: 8, bottom: 0, left: -22 }}>
            <XAxis dataKey="month" tick={{ fill: C.faint, fontSize: 10, fontFamily: MONO }} axisLine={{ stroke: C.line }} tickLine={false} />
            <YAxis domain={[0, 1]} tick={{ fill: C.faint, fontSize: 10, fontFamily: MONO }} axisLine={false} tickLine={false} />
            <ReferenceLine y={0.75} stroke={C.escalate} strokeDasharray="3 3" strokeOpacity={0.5} />
            <ReferenceLine y={0.55} stroke={C.act} strokeDasharray="3 3" strokeOpacity={0.5} />
            <Tooltip contentStyle={{ background: C.panelHi, border: `1px solid ${C.line}`, borderRadius: 6, fontFamily: MONO, fontSize: 11 }} labelStyle={{ color: C.dim }} />
            <Line type="monotone" dataKey="score" stroke={b.c} strokeWidth={2.5} dot={{ r: 2, fill: b.c }} />
          </LineChart>
        </ResponsiveContainer>
      </div>

      {/* why-trail */}
      <SectionTitle>Why this account is flagged</SectionTitle>
      <div style={{ marginBottom: 18 }}>
        {detail.why_trail.map((w, i) => (
          <div key={i} style={{ marginBottom: 9 }}>
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11.5, marginBottom: 3 }}>
              <span style={{ color: C.text }}>{w.feature} <span style={{ color: C.faint, fontFamily: MONO }}>= {w.value}</span></span>
              <span style={{ fontFamily: MONO, color: w.impact > 0 ? C.escalate : C.monitor }}>{w.impact > 0 ? "+" : ""}{w.impact}</span>
            </div>
            <div style={{ height: 6, background: C.lineSoft, borderRadius: 3, overflow: "hidden" }}>
              <div style={{ width: `${(Math.abs(w.impact) / maxImpact) * 100}%`, height: "100%", background: w.impact > 0 ? C.escalate : C.monitor, borderRadius: 3 }} />
            </div>
          </div>
        ))}
      </div>

      {/* counterfactual */}
      {cf && cf.top_lever && (
        <>
          <SectionTitle>What would lower the risk</SectionTitle>
          <div style={{ background: C.panelHi, border: `1px solid ${C.line}`, borderRadius: 8, padding: "12px 14px" }}>
            <div style={{ fontSize: 12.5, color: C.text, marginBottom: 8, lineHeight: 1.5 }}>
              Most effective lever: reduce <b style={{ color: C.accent }}>{cf.top_lever.feature}</b> from{" "}
              <span style={{ fontFamily: MONO }}>{cf.top_lever.from}</span> → <span style={{ fontFamily: MONO }}>{cf.top_lever.to}</span>,
              lowering risk to <span style={{ fontFamily: MONO, color: BAND[bandOf(cf.top_lever.new_score)].c }}>{cf.top_lever.new_score.toFixed(2)}</span>.
            </div>
            <div style={{ fontSize: 12, color: C.dim, borderTop: `1px solid ${C.line}`, paddingTop: 8 }}>
              If the borrower fully recovers, risk falls to{" "}
              <span style={{ fontFamily: MONO, color: BAND[bandOf(cf.recovered_score)].c, fontWeight: 700 }}>{cf.recovered_score.toFixed(2)}</span>{" "}
              <span style={{ color: BAND[bandOf(cf.recovered_score)].c }}>({BAND[bandOf(cf.recovered_score)].label})</span>.
            </div>
          </div>
        </>
      )}
    </div>
  );
}

function Fairness({ data }) {
  if (!data) return <div style={{ padding: 24, color: C.faint, fontFamily: MONO }}>Loading fairness audit…</div>;
  const eo = data.equal_opportunity_diff, dp = data.demographic_parity_diff;
  const flag = (v) => (v > 0.1 ? C.escalate : v > 0.05 ? C.act : C.monitor);
  return (
    <div style={{ padding: 16, maxWidth: 820 }}>
      <div style={{ background: C.panel, border: `1px solid ${C.line}`, borderRadius: 10, padding: 18, marginBottom: 14 }}>
        <div style={{ fontSize: 13, fontWeight: 700, marginBottom: 4 }}>Bias audit across borrower groups</div>
        <div style={{ fontSize: 12, color: C.dim, marginBottom: 16 }}>Continuous fairness monitoring — required under fair-lending rules. A model can be accurate overall yet treat groups unequally.</div>
        <table style={{ width: "100%", borderCollapse: "collapse", fontFamily: MONO, fontSize: 12.5 }}>
          <thead><tr style={{ color: C.faint, fontSize: 10, textAlign: "left" }}>
            <th style={{ padding: "6px 0" }}>GROUP</th><th>ACCOUNTS</th><th>FLAG RATE</th><th>DEFAULT RATE</th><th>DETECTION (TPR)</th>
          </tr></thead>
          <tbody>
            {data.groups.map((g) => (
              <tr key={g.group} style={{ borderTop: `1px solid ${C.lineSoft}` }}>
                <td style={{ padding: "10px 0", fontWeight: 700 }}>Group {g.group}</td>
                <td>{g.accounts}</td><td>{pct(g.flag_rate)}</td><td>{pct(g.default_rate)}</td><td>{pct(g.true_positive_rate)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 14 }}>
        <Metric label="Demographic parity difference" value={dp} color={flag(dp)}
          note="Gap in flag rate between groups. Lower is fairer." />
        <Metric label="Equal-opportunity difference" value={eo} color={flag(eo)}
          note="Gap in detecting true defaults between groups. Lower is fairer." />
      </div>
      <div style={{ marginTop: 14, background: C.panel, border: `1px solid ${C.line}`, borderRadius: 10, padding: 16, fontSize: 12.5, color: C.dim, lineHeight: 1.6 }}>
        <b style={{ color: C.text }}>Reading it:</b> flag rates are nearly equal (parity gap {dp}), but the model detects a smaller share of Group B's true defaults
        (equal-opportunity gap {eo}). That gap is the kind of finding a fairness audit exists to surface — it would prompt threshold or reweighting review before the model goes live.
      </div>
    </div>
  );
}

function bandOf(s) { return s >= 0.75 ? "escalate" : s >= 0.55 ? "act" : s >= 0.30 ? "watch" : "monitor"; }
function SectionTitle({ children }) { return <div style={{ fontSize: 10.5, fontWeight: 700, letterSpacing: 1.2, color: C.dim, textTransform: "uppercase", marginBottom: 10 }}>{children}</div>; }
function Kpi({ label, value, color, mono }) {
  return (
    <div style={{ minWidth: 70 }}>
      <div style={{ fontSize: 9, letterSpacing: 0.8, color: C.faint, textTransform: "uppercase", fontWeight: 700 }}>{label}</div>
      <div style={{ fontFamily: mono ? MONO : UI, fontSize: 18, fontWeight: 800, color: color || C.text, marginTop: 2 }}>{value}</div>
    </div>
  );
}
function Tab({ id, tab, setTab, children }) {
  const on = tab === id;
  return <button className="chip" onClick={() => setTab(id)} style={on ? { background: C.accent, color: "#0B0F17", borderColor: "transparent" } : {}}>{children}</button>;
}
function Metric({ label, value, color, note }) {
  return (
    <div style={{ background: C.panel, border: `1px solid ${C.line}`, borderRadius: 10, padding: 16 }}>
      <div style={{ fontSize: 11, color: C.dim, marginBottom: 8 }}>{label}</div>
      <div style={{ fontFamily: MONO, fontSize: 30, fontWeight: 800, color }}>{value}</div>
      <div style={{ fontSize: 11, color: C.faint, marginTop: 6 }}>{note}</div>
    </div>
  );
}
