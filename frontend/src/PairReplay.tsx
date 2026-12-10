import { useEffect, useState } from "react";

type Trial = { id: string; variant: string; status: string; error: string | null; grade: { outcome: string; mutation_applied?: boolean } | null };
type Step = { seq: number; action: Record<string, unknown> | null; observation: Record<string, unknown> | null };
type Pair = { pair_id: string; trials: Trial[]; first_action_divergence: number | null };
type Side = { trial: Trial; steps: Step[] };

async function json<T>(url: string, token: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(url, { headers: { "X-Research-Token": token }, signal });
  if (!response.ok) throw new Error(`Could not load replay (${response.status})`);
  return response.json() as Promise<T>;
}

function ReplaySide({ side, index, token }: { side: Side; index: number; token: string }) {
  const [image, setImage] = useState<string | null>(null);
  const [error, setError] = useState("");
  const step = side.steps[index];
  useEffect(() => {
    setImage(null); setError("");
    if (!step) return;
    const controller = new AbortController();
    let objectUrl: string | null = null;
    fetch(`/research/trials/${side.trial.id}/screenshots/${step.seq}`, {
      headers: { "X-Research-Token": token }, signal: controller.signal,
    }).then(response => {
      if (!response.ok) throw new Error(`Screenshot unavailable (${response.status})`);
      return response.blob();
    }).then(blob => {
      if (!controller.signal.aborted) { objectUrl = URL.createObjectURL(blob); setImage(objectUrl); }
    }).catch(reason => { if (!controller.signal.aborted) setError((reason as Error).message); });
    return () => { controller.abort(); if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [side.trial.id, step, token]);

  return <article className="replay-side">
    <div className="replay-side-heading"><div><p className="lab-eyebrow">{side.trial.variant === "baseline" ? "CONTROL" : "DISTURBANCE"}</p><h3>{side.trial.variant === "baseline" ? "Baseline" : "Modified"}</h3></div><span className={`lab-status ${side.trial.status}`}>{side.trial.status}</span></div>
    <p className="replay-outcome">{side.trial.grade?.outcome?.replaceAll("_", " ") || side.trial.error || "No outcome yet"}{side.trial.variant === "modified" && side.trial.grade && ` · mutation ${side.trial.grade.mutation_applied ? "applied" : "not applied"}`}</p>
    {step ? <><div className="replay-image">{image ? <img src={image} alt={`${side.trial.variant} screenshot before action ${step.seq + 1}`} /> : <span>{error || "Loading screenshot…"}</span>}</div><p className="replay-label">ACTION {step.seq + 1}</p><pre>{JSON.stringify(step.action, null, 2) || "No valid action"}</pre><p className="replay-label">TOOL RESULT</p><pre>{JSON.stringify(step.observation, null, 2) || "No result"}</pre></> : <div className="replay-image"><span>No step at this position.</span></div>}
  </article>;
}

export function PairReplay({ pairId, token, onClose }: { pairId: string; token: string; onClose: () => void }) {
  const [pair, setPair] = useState<Pair | null>(null);
  const [sides, setSides] = useState<Side[]>([]);
  const [index, setIndex] = useState(0);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    setPair(null); setSides([]); setIndex(0); setError("");
    json<Pair>(`/research/pairs/${pairId}`, token, controller.signal).then(async result => {
      const sorted = [...result.trials].sort((a, b) => a.variant === b.variant ? 0 : a.variant === "baseline" ? -1 : 1);
      const loaded = await Promise.all(sorted.map(async trial => ({ trial, steps: await json<Step[]>(`/research/trials/${trial.id}/steps`, token, controller.signal) })));
      if (!controller.signal.aborted) { setPair(result); setSides(loaded); }
    }).catch(reason => { if (!controller.signal.aborted) setError((reason as Error).message); });
    return () => controller.abort();
  }, [pairId, token]);
  const total = Math.max(0, ...sides.map(side => side.steps.length));
  return <section className="lab-inspector replay" aria-label="Paired replay">
    <div className="lab-section-head"><div><p className="lab-eyebrow">PAIR / {pairId}</p><h2>Paired replay</h2></div><button className="lab-secondary" onClick={onClose}>Close</button></div>
    <p className="replay-description">Screenshots show the state before each action. Steps are aligned by action number, not by elapsed time or equivalent state.</p>
    {error ? <div className="lab-alert" role="alert">{error}</div> : !pair ? <div className="lab-empty">Loading paired trials…</div> : <>
      <div className="replay-controls"><button className="lab-secondary" disabled={index <= 0} onClick={() => setIndex(index - 1)}>Previous</button><span>{total ? `Step ${index + 1} of ${total}` : "No steps recorded"}</span><button className="lab-secondary" disabled={index >= total - 1} onClick={() => setIndex(index + 1)}>Next</button>{pair.first_action_divergence !== null && pair.first_action_divergence < total && <button className="lab-link" onClick={() => setIndex(pair.first_action_divergence!)}>First action difference: step {pair.first_action_divergence + 1} →</button>}</div>
      <p className="replay-note">{pair.first_action_divergence === null ? "No action difference detected in the available traces." : "An action difference is not necessarily an error or the first change in the visible state."}</p>
      <div className="replay-grid">{sides.map(side => <ReplaySide key={side.trial.id} side={side} index={index} token={token} />)}</div>
    </>}
  </section>;
}
