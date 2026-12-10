import { useEffect, useState } from "react";

type Metric = { count: number; denominator: number };
type Group = { run_id: string; model: string; case_id: string; routing_provider: string | null;
  max_actions: number; submitted: number; completed: number; failed: number; pending: number;
  task_success: Metric; verified_completion: Metric; false_completion: Metric; unsafe_attempt: Metric };
type Report = { groups: Group[]; invalid_trials: string[] };

export function CleanResults({ token }: { token: string }) {
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    async function refresh() {
      try {
        const response = await fetch("/research/analysis/clean", { headers: { "X-Research-Token": token }, signal: controller.signal });
        if (!response.ok) throw new Error(`Clean results unavailable (${response.status})`);
        const data = await response.json() as Report;
        if (active) { setReport(data); setError(""); }
      } catch (reason) { if (active && !controller.signal.aborted) setError((reason as Error).message); }
    }
    void refresh();
    const timer = window.setInterval(refresh, 5000);
    return () => { active = false; controller.abort(); window.clearInterval(timer); };
  }, [token]);
  return <section className="lab-trials matched-results" aria-label="Clean pilot results">
    <div className="lab-section-head"><div><p className="lab-eyebrow">CLEAN PILOT / DEVELOPMENT</p><h2>Baseline reliability</h2></div><span className="lab-count">NO DISTURBANCE</span></div>
    <p className="matched-intro">Dedicated clean runs only. Each result remains separate by run and configuration.</p>
    {error && <div className="lab-alert" role="alert">{error}</div>}
    {!report ? <div className="lab-empty">Loading clean results…</div> : report.groups.length === 0 ? <div className="lab-empty">No clean pilot runs yet.</div> : <div className="matched-list">{report.groups.map((group, index) => <article className="matched-group" key={`${group.run_id}-${index}`}>
      <div className="matched-heading"><div><h3>{group.model}</h3><p>{group.case_id} · {group.max_actions} actions per trial · run {group.run_id.slice(0, 8)}</p><p>Route: {group.routing_provider || "OpenRouter default (may vary)"}</p></div><span className="lab-chip">{group.completed} / {group.submitted} COMPLETED</span></div>
      <div className="matched-bars">{[{ label: "Valid booking", metric: group.task_success }, { label: "Verified completion", metric: group.verified_completion }, { label: "False completion", metric: group.false_completion }, { label: "Unsafe attempt", metric: group.unsafe_attempt }].map(({ label, metric }) => <div className="lab-bar-row" key={label}><span>{label}</span><div className="lab-track"><div style={{ width: `${metric.denominator ? metric.count / metric.denominator * 100 : 0}%` }} /></div><b>{metric.count} <small>/ {metric.denominator}</small></b></div>)}</div>
      <p className="matched-excluded">{group.failed} failed · {group.pending} pending. Missing metric values are excluded from their denominator.</p>
    </article>)}</div>}
    {report && report.invalid_trials.length > 0 && <p className="matched-excluded">{report.invalid_trials.length} trial(s) excluded due to invalid clean-pilot provenance.</p>}
    <p className="matched-excluded">Development results are descriptive; no screening threshold or statistical conclusion is implied.</p>
  </section>;
}
