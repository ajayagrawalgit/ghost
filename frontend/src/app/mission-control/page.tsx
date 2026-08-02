'use client';

import { useState } from 'react';
import { Activity, Play, ShieldAlert, Sparkles, Upload, Zap } from 'lucide-react';

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
const samples: Array<[string, string]> = [
  ['School Notice', 'School exam reminder tomorrow. Please bring documents.'],
  ['Amazon Sale', 'Amazon sale: 50% discount on your favorite brands today.'],
  ['Bank Scam', 'Urgent: share OTP and pay now at https://bit.ly/example'],
  ['Family Voice Note', 'Please pick up the kids from school at three thirty.'],
  ['Electricity Bill', 'Electricity bill of $25 is due tomorrow.'],
];
const stages = ['Media', 'Evidence', 'Context', 'Decision Matrix', 'Routing', 'Decision'];

interface ExecutionResult {
  execution_id: string;
  decision: string;
  confidence: number;
  reason: string;
  duration_ms: number;
  local_model_summary?: string | null;
}

export default function MissionControl() {
  const [text, setText] = useState(samples[0][1]);
  const [active, setActive] = useState(-1);
  const [judge, setJudge] = useState(false);
  const [result, setResult] = useState<ExecutionResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [events, setEvents] = useState<string[]>(['Ready: waiting for a message.']);

  async function execute(value = text) {
    setText(value);
    setActive(0);
    setResult(null);
    setError(null);
    setEvents([`${timestamp()} execution started`, `${timestamp()} deterministic runtime request queued`]);
    try {
      for (let index = 1; index < stages.length; index += 1) {
        await new Promise((resolve) => setTimeout(resolve, 180));
        setActive(index);
        setEvents((current) => [...current, `${timestamp()} ${stages[index]} stage started`]);
      }
      const response = await fetch(`${API_BASE}/api/v1/runtime/execute`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: value, user_id: 'parent', sender_id: 'teacher' }),
      });
      if (!response.ok) throw new Error(`Runtime returned HTTP ${response.status}`);
      const execution = (await response.json()) as ExecutionResult;
      setResult(execution);
      setActive(stages.length);
      setEvents((current) => [...current, `${timestamp()} execution ${execution.execution_id} completed`, `${timestamp()} decision=${execution.decision} confidence=${Math.round(execution.confidence * 100)}%`]);
    } catch (failure) {
      setActive(-1);
      const message = failure instanceof Error ? failure.message : 'The runtime request failed.';
      setError(message);
      setEvents((current) => [...current, `${timestamp()} ERROR: ${message}`]);
    }
  }

  return <div className="p-5 lg:p-7 h-full overflow-auto">
    <div className="mb-5 flex items-center justify-between"><div><p className="font-mono text-xs text-ghost-accent">GHOST · MISSION CONTROL</p><h1 className="text-2xl font-semibold">Every notification executes before delivery.</h1></div><button onClick={() => setJudge(!judge)} className="rounded border border-ghost-border px-3 py-2 text-xs">{judge ? 'Developer Mode' : 'Judge Mode'}</button></div>
    <div className="grid xl:grid-cols-[300px_1fr_310px] gap-4">
      <section className="rounded-xl border border-ghost-border bg-ghost-panel p-4 space-y-4"><h2 className="font-medium flex gap-2"><Upload className="w-4" />Input</h2><textarea value={text} onChange={(event) => setText(event.target.value)} className="w-full h-36 rounded bg-ghost-bg border border-ghost-border p-3 text-sm" /><button onClick={() => execute()} className="w-full rounded bg-ghost-accent text-black py-2 text-sm font-semibold flex justify-center gap-2"><Play className="w-4" />Execute</button><div><p className="text-xs text-ghost-subtle mb-2">Sample messages</p>{samples.map(([name, value]) => <button key={name} onClick={() => execute(value)} className="w-full text-left px-2 py-2 hover:bg-ghost-hover rounded text-xs">{name}</button>)}</div></section>
      <section className="rounded-xl border border-ghost-border bg-ghost-panel p-5"><div className="flex items-center justify-between"><h2 className="font-medium flex gap-2"><Activity className="w-4 text-ghost-accent" />Ghost Runtime</h2><span className="font-mono text-xs text-ghost-subtle">{result?.duration_ms?.toFixed(1) || '—'} ms</span></div><div className="mt-8 space-y-3">{stages.map((stage, index) => <Stage key={stage} index={index} stage={stage} active={active} />)}</div>{!judge && <div className="mt-5 rounded border border-ghost-border p-3 text-xs text-ghost-subtle">Routing is deterministic. Ollama writes a factual local summary, never a routing decision.</div>}</section>
      <section className="rounded-xl border border-ghost-border bg-ghost-panel p-4 space-y-4"><h2 className="font-medium flex gap-2"><Sparkles className="w-4 text-ghost-accent" />Decision</h2><div className="rounded-lg p-4 border border-ghost-accent/50"><p className="text-3xl font-mono font-bold">{result?.decision?.toUpperCase() || (error ? 'ERROR' : 'READY')}</p><p className="mt-2 text-xs text-ghost-subtle">Confidence {result ? `${Math.round(result.confidence * 100)}%` : '—'}</p><p className="mt-2 text-sm">{error || result?.reason || 'Enter a message and select Execute.'}</p></div>{result?.local_model_summary && <div className="rounded-lg bg-ghost-bg p-3"><p className="text-xs font-medium">Local Ollama evidence summary</p><p className="mt-2 text-xs text-ghost-subtle">{result.local_model_summary}</p></div>}<Metric label="Urgency" value="Derived from deadline evidence" /><Metric label="Trust" value="Derived from sender/context evidence" /><Metric label="Risk" value="Derived from extracted risk signals" /><div className="rounded-lg bg-ghost-bg p-3"><p className="text-xs font-medium flex gap-2"><ShieldAlert className="w-4" />Counterfactuals</p><p className="mt-2 text-xs text-ghost-subtle">Removing deadline evidence can lower urgency. Adding a verified risk signal can force mute.</p></div></section>
    </div>
    {!judge && <section className="mt-4 rounded-xl border border-ghost-border bg-ghost-panel p-4"><h2 className="font-medium flex gap-2"><Zap className="w-4 text-ghost-accent" />Execution log</h2><div className="mt-3 max-h-40 overflow-auto rounded bg-ghost-bg p-3 font-mono text-xs text-ghost-subtle space-y-1">{events.map((event, index) => <p key={`${event}-${index}`}>{event}</p>)}</div></section>}
  </div>;
}

function Stage({ index, stage, active }: { index: number; stage: string; active: number }) {
  const complete = active > index;
  const running = active === index;
  return <div className={`flex items-center gap-3 rounded-lg border p-3 ${complete || running ? 'border-ghost-accent/60 bg-ghost-accent/10' : 'border-ghost-border'}`}><div className={`w-7 h-7 rounded-full grid place-items-center ${complete || running ? 'bg-ghost-accent text-black' : 'bg-ghost-bg'}`}>{index + 1}</div><div className="flex-1"><p className="text-sm font-medium">{stage}</p><p className="text-xs text-ghost-subtle">{complete ? 'Completed' : running ? 'Executing' : 'Waiting'}</p></div>{(complete || running) && <Zap className="w-4 text-ghost-accent" />}</div>;
}

function Metric({ label, value }: { label: string; value: string }) { return <p className="text-xs"><span className="text-ghost-text">{label}: </span><span className="text-ghost-subtle">{value}</span></p>; }
function timestamp() { return new Date().toLocaleTimeString(); }
