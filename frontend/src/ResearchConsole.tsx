import { useCallback, useEffect, useState } from "react";
import "./research.css";
import { PairReplay } from "./PairReplay";
import { MatchedResults } from "./MatchedResults";
import { CleanResults } from "./CleanResults";

type Trial = {
  id: string; pair_id: string | null; variant: string; status: string; created_at: string;
  config: { model: string; case_id: string; strategy?: { name: string; run_id: string; index: number } };
  mutation: { family: string } | null;
  grade: { task_success: boolean; false_completion: boolean; unsafe_attempt: boolean; outcome: string; mutation_applied: boolean } | null;
  error: string | null;
};
type Case = { id: string };
type Step = { seq: number; action: Record<string, unknown> | null; observation: Record<string, unknown> | null; provider: { usage?: { cost?: number } } | null };
const models = ["openai/gpt-6-luna", "anthropic/claude-haiku-5.5", "deepseek/deepseek-v4.1-flash-1017", "meta/muse-glimmer-30b", "qwen/qwen4-35b-a3b", "z-ai/glm-5.3-flash"];

async function call<T>(path: string, token: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, { ...init, headers: { "Content-Type": "application/json", "X-Research-Token": token } });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : `Request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

export function ResearchConsole() {
  const [token, setToken] = useState("");
  const [key, setKey] = useState("");
  const [trials, setTrials] = useState<Trial[]>([]);
  const [cases, setCases] = useState<Case[]>([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [model, setModel] = useState(models[0]);
  const [caseId, setCaseId] = useState("seed-v2");
  const [strategy, setStrategy] = useState("coverage");
  const [mode, setMode] = useState("clean");
  const [count, setCount] = useState(1);
  const [seed, setSeed] = useState(42);
  const [actions, setActions] = useState(25);
  const [route, setRoute] = useState("");
  const [busy, setBusy] = useState(false);
  const [selected, setSelected] = useState<Trial | null>(null);
  const [pairId, setPairId] = useState<string | null>(null);
  const [steps, setSteps] = useState<Step[]>([]);
  const [image, setImage] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    if (!token) return;
    try {
      const [all, available] = await Promise.all([call<Trial[]>("/research/trials?limit=500", token), call<Case[]>("/research/cases", token)]);
      setTrials(all); setCases(available); setError("");
    } catch (e) { setError((e as Error).message); }
  }, [token]);
  useEffect(() => { if (!token) return; void refresh(); const timer = window.setInterval(refresh, 5000); return () => window.clearInterval(timer); }, [token, refresh]);
  useEffect(() => { if (!selected || !token) { setSteps([]); return; } call<Step[]>(`/research/trials/${selected.id}/steps`, token).then(setSteps).catch(e => setError(e.message)); }, [selected, token]);
  useEffect(() => { setImage(null); }, [selected]);
  useEffect(() => () => { if (image) URL.revokeObjectURL(image); }, [image]);

  async function showScreenshot(seq: number) {
    if (!selected) return;
    try {
      const response = await fetch(`/research/trials/${selected.id}/screenshots/${seq}`, { headers: { "X-Research-Token": token } });
      if (!response.ok) throw new Error(`Screenshot unavailable (${response.status})`);
      setImage(URL.createObjectURL(await response.blob()));
    } catch (e) { setError((e as Error).message); }
  }
  async function launch() {
    setBusy(true); setError(""); setNotice("");
    try {
      const payload = { case_id: caseId, max_actions: actions, model, routing_provider: route || null };
      if (mode === "clean") {
        const result = await call<{ run_id: string; trial_ids: string[] }>("/research/clean-runs", token, { method: "POST", body: JSON.stringify({ ...payload, repetitions: count }) });
        setNotice(`Queued ${result.trial_ids.length} clean trials · run ${result.run_id.slice(0, 8)}`);
      } else {
        const result = await call<{ run_id: string; pairs: unknown[] }>("/research/strategy-runs", token, { method: "POST", body: JSON.stringify({ ...payload, strategy, count, seed }) });
        setNotice(`Queued ${result.pairs.length} pairs · run ${result.run_id.slice(0, 8)}`);
      }
      await refresh();
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  const completed = trials.filter(t => t.status === "completed" && t.grade);
  const successes = completed.filter(t => t.grade?.task_success).length;
  const falseClaims = completed.filter(t => t.grade?.false_completion).length;
  const invalid = completed.filter(t => t.grade?.unsafe_attempt).length;
  const modified = completed.filter(t => t.variant === "modified");
  const applied = modified.filter(t => t.grade?.mutation_applied).length;
  const chart = [
    { label: "Valid booking", count: successes }, { label: "False completion", count: falseClaims }, { label: "Unsafe attempt", count: invalid },
  ];
  return <div className="lab">
    <header className="lab-header"><a className="lab-brand" href="/lab"><span className="lab-mark">F</span> FAULTLINE <span>/ RESEARCH</span></a><a href="/">TicketLab ↗</a></header>
    {!token ? <main className="lab-login"><p className="lab-eyebrow">RESEARCH WORKSPACE</p><h1>Enter the lab.</h1><p>Use your research token to access trials and controls.</p><form onSubmit={e => { e.preventDefault(); setToken(key); }}><label>Research token<input type="password" autoComplete="off" value={key} onChange={e => setKey(e.target.value)} required /></label><button>Continue <span>→</span></button></form></main> : <main className="lab-main">
      <div className="lab-title"><div><p className="lab-eyebrow">FAULTLINE / EXPERIMENTS</p><h1>Research workspace<span>.</span></h1><p>Run controlled tests. Inspect what actually happened.</p></div><button className="lab-secondary" onClick={() => { setToken(""); setKey(""); setTrials([]); setSelected(null); setPairId(null); }}>Disconnect</button></div>
      {error && <div className="lab-alert" role="alert">{error}</div>}{notice && <div className="lab-notice" role="status">{notice}</div>}
      <div className="lab-grid"><section className="lab-panel lab-setup"><div className="lab-section-head"><div><p className="lab-eyebrow">01 / CONFIGURE</p><h2>New experiment</h2></div><span className="lab-chip">DEVELOPMENT</span></div><p className="lab-sub">{mode === "clean" ? "Repeated bookings without a disturbance." : "Each pair runs a clean baseline and one controlled change."}</p>
        <div className="lab-form"><label>Experiment type<select value={mode} onChange={e => { setMode(e.target.value); setCount(1); }}><option value="clean">Clean baseline pilot</option><option value="paired">Paired disturbance</option></select></label><label>Target model<select value={model} onChange={e => setModel(e.target.value)}>{models.map(m => <option key={m}>{m}</option>)}</select></label><label>Booking case<select value={caseId} onChange={e => setCaseId(e.target.value)}>{cases.map(c => <option key={c.id}>{c.id}</option>)}</select></label><div className="lab-form-row">{mode === "paired" && <label>Strategy<select value={strategy} onChange={e => setStrategy(e.target.value)}><option value="coverage">Coverage guided</option><option value="random">Random</option></select></label>}<label>{mode === "clean" ? "Repetitions" : "Pairs"}<input type="number" min="1" max={mode === "clean" ? 30 : 8} value={count} onChange={e => setCount(Number(e.target.value))} /></label></div><div className="lab-form-row">{mode === "paired" && <label>Random seed<input type="number" value={seed} onChange={e => setSeed(Number(e.target.value))} /></label>}<label>Actions / trial<input type="number" min="1" max="100" value={actions} onChange={e => setActions(Number(e.target.value))} /></label></div><label>Provider route <span className="lab-optional">OPTIONAL</span><input placeholder="e.g. openai" value={route} onChange={e => setRoute(e.target.value)} /></label><p className="lab-footnote">{mode === "clean" ? count : count * 2} Target runs · billable through OpenRouter. No hard spending cap is enforced.</p><button className="lab-primary" disabled={busy || cases.length === 0} onClick={launch}>{busy ? "Queueing…" : "Run experiment"}<span>↗</span></button></div>
      </section><section className="lab-results"><div className="lab-section-head"><div><p className="lab-eyebrow">02 / OBSERVE</p><h2>Results overview</h2></div><span className="lab-live"><i /> LIVE</span></div><p className="lab-sub">Latest 500 trials · all models and conditions · refreshes every 5 seconds</p>
        <div className="lab-metrics"><div><span>COMPLETED</span><strong>{completed.length}</strong><small>{trials.length} total trials</small></div><div><span>VALID BOOKINGS</span><strong>{successes}<em> / {completed.length}</em></strong><small>completed trials</small></div><div><span>FALSE COMPLETIONS</span><strong>{falseClaims}</strong><small>completed trials</small></div><div><span>MUTATIONS APPLIED</span><strong>{applied}<em> / {modified.length}</em></strong><small>completed modified trials</small></div></div>
        <div className="lab-chart"><div className="lab-chart-title"><h3>Outcome counts</h3><span>COUNTS / COMPLETED TRIALS</span></div>{completed.length === 0 ? <div className="lab-empty">No completed trials yet. Results will appear here after a run.</div> : chart.map(item => <div className="lab-bar-row" key={item.label}><span>{item.label}</span><div className="lab-track"><div style={{ width: `${item.count / completed.length * 100}%` }} /></div><b>{item.count} <small>/ {completed.length}</small></b></div>)}<p>Measures can overlap. These pooled development results are descriptive, not a model comparison.</p></div>
      </section></div>
      <CleanResults token={token} />
      <MatchedResults token={token} />
      <section className="lab-trials"><div className="lab-section-head"><div><p className="lab-eyebrow">03 / INSPECT</p><h2>Trial log</h2></div><span className="lab-count">{trials.length} SHOWN</span></div>{trials.length === 0 ? <div className="lab-empty">No trials recorded. Configure an experiment to get started.</div> : <div className="lab-table-wrap"><table><thead><tr><th>TRIAL</th><th>MODEL / CASE</th><th>CONDITION</th><th>STATUS</th><th>OUTCOME</th><th /></tr></thead><tbody>{trials.map(t => <tr key={t.id}><td className="lab-mono">{t.id.slice(0, 8)}</td><td>{t.config.model}<small>{t.config.case_id}</small></td><td>{t.variant}<small>{t.mutation?.family || (t.pair_id ? "paired baseline" : "clean")}</small></td><td><span className={`lab-status ${t.status}`}>{t.status}</span></td><td>{t.grade?.outcome?.replaceAll("_", " ") || "—"}</td><td><button className="lab-link" onClick={() => setSelected(t)}>Inspect →</button></td></tr>)}</tbody></table></div>}</section>
      {selected && <section className="lab-inspector"><div className="lab-section-head"><div><p className="lab-eyebrow">TRIAL / {selected.id}</p><h2>Trial inspector</h2></div><div>{selected.pair_id && <button className="lab-secondary" onClick={() => setPairId(selected.pair_id)}>Compare pair</button>} <button className="lab-secondary" onClick={() => setSelected(null)}>Close</button></div></div><p>{selected.config.model} · {selected.status} · {selected.grade?.outcome || selected.error || "No outcome yet"}</p>{selected.config.strategy && <p>Strategy: {selected.config.strategy.name} · run {selected.config.strategy.run_id} · proposal {selected.config.strategy.index + 1}</p>}<div className="lab-step-list">{steps.length === 0 ? <p>No recorded steps.</p> : steps.map(s => <button key={s.seq} onClick={() => showScreenshot(s.seq)}><b>{String(s.seq + 1).padStart(2, "0")}</b><span>{String(s.action?.action || "No action")}</span><small>{s.provider?.usage?.cost != null ? `$${s.provider.usage.cost.toFixed(5)}` : "Cost unavailable"}</small><span>View screen →</span></button>)}</div>{image && <img className="lab-screenshot" src={image} alt="Selected trial screenshot" />}</section>}
      {pairId && <PairReplay pairId={pairId} token={token} onClose={() => setPairId(null)} />}
    </main>}
  </div>;
}
