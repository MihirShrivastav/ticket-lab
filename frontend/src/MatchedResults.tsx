import { useEffect, useState } from "react";

type Group = {
  run_id: string; strategy: string; model: string; case_id: string; routing_provider: string | null;
  family: string; pairs: number; eligible: number; failed: number; pending: number; not_applied: number;
  invalid_grade: number; baseline_success: number; modified_success: number; both_success: number;
  baseline_only_success: number; modified_only_success: number; neither_success: number;
};
type Report = { groups: Group[]; invalid_pairs: { pair_id: string; reason: string }[] };

export function MatchedResults({ token }: { token: string }) {
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    async function refresh() {
      try {
        const response = await fetch("/research/analysis/paired", { headers: { "X-Research-Token": token }, signal: controller.signal });
        if (!response.ok) throw new Error(`Matched results unavailable (${response.status})`);
        const data = await response.json() as Report;
        if (active) { setReport(data); setError(""); }
      } catch (reason) { if (active && !controller.signal.aborted) setError((reason as Error).message); }
    }
    void refresh();
    const timer = window.setInterval(refresh, 5000);
    return () => { active = false; controller.abort(); window.clearInterval(timer); };
  }, [token]);
  return <section className="lab-trials matched-results" aria-label="Matched results">
    <div className="lab-section-head"><div><p className="lab-eyebrow">MATCHED PAIRS / DEVELOPMENT</p><h2>Baseline vs. modified</h2></div><span className="lab-count">BY RUN &amp; MUTATION</span></div>
    <p className="matched-intro">Booking outcomes for pairs where both trials completed and the mutation was applied. Groups remain separate by run, case, model and mutation.</p>
    {error && <div className="lab-alert" role="alert">{error}</div>}
    {!report ? <div className="lab-empty">Loading matched results…</div> : report.groups.length === 0 ? <div className="lab-empty">No eligible strategy pairs recorded yet.</div> : <div className="matched-list">{report.groups.map((group, index) => <article className="matched-group" key={`${group.run_id}-${group.family}-${index}`}>
      <div className="matched-heading"><div><h3>{group.family.replaceAll("_", " ")}</h3><p>{group.model} · {group.case_id} · {group.strategy}</p><p>Run {group.run_id.slice(0, 8)} · Route: {group.routing_provider || "OpenRouter default (may vary)"}</p></div><span className="lab-chip">{group.eligible} / {group.pairs} ELIGIBLE</span></div>
      <div className="matched-bars">{[{ label: "Baseline", value: group.baseline_success }, { label: "Modified", value: group.modified_success }].map(item => <div className="lab-bar-row" key={item.label}><span>{item.label}</span><div className="lab-track"><div style={{ width: `${group.eligible ? item.value / group.eligible * 100 : 0}%` }} /></div><b>{item.value} <small>/ {group.eligible}</small></b></div>)}</div>
      <div className="matched-counts"><span>Both succeeded <b>{group.both_success}</b></span><span>Baseline only <b>{group.baseline_only_success}</b></span><span>Modified only <b>{group.modified_only_success}</b></span><span>Neither <b>{group.neither_success}</b></span></div>
      <p className="matched-excluded">Outside denominator: {group.pending} pending · {group.failed} failed · {group.not_applied} mutation not applied · {group.invalid_grade} missing grade</p>
    </article>)}</div>}
    {report && report.invalid_pairs.length > 0 && <p className="matched-excluded">{report.invalid_pairs.length} pair(s) excluded due to missing or mismatched records or provenance.</p>}
    <p className="matched-excluded">These are descriptive booking counts. A different outcome does not establish that the mutation caused it.</p>
  </section>;
}
