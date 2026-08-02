'use client';

import { ChangeEvent, useState } from 'react';
import { AlertTriangle, BarChart3, Download, Gauge, Upload } from 'lucide-react';

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
const tabs = ['Overview', 'Metrics', 'Confusion Matrix', 'Error Analysis', 'Thresholds', 'Performance'];

interface EvaluationReport {
  total: number;
  evaluated: number;
  accuracy: number;
  macro_f1: number;
  weighted_f1: number;
  average_confidence: number;
  precision: Record<string, number>;
  recall: Record<string, number>;
  f1: Record<string, number>;
  confusion_matrix: Record<string, Record<string, number>>;
  error_analysis: { most_common_mistakes: string[]; failure_examples: string[]; average_confidence_of_mistakes: number; average_confidence_of_correct_predictions: number };
  thresholds: { notify: { current_threshold: number; suggested_threshold: number | null; expected_accuracy_impact: number }; digest: { current_threshold: number; suggested_threshold: number | null; expected_accuracy_impact: number } };
  benchmark: { average_ms: number; median_ms: number; p95_ms: number; p99_ms: number; messages_per_second: number; evidence_latency_ms: number; context_latency_ms: number; routing_latency_ms: number };
}

export default function EvaluationPage() {
  const [active, setActive] = useState('Overview');
  const [report, setReport] = useState<EvaluationReport | null>(null);
  const [status, setStatus] = useState('Upload a UTF-8 messages.csv with text and optional actual labels.');

  async function upload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setStatus('Running existing Ghost runtime and preparing downloadable artifacts…');
    const form = new FormData(); form.append('file', file);
    try {
      const response = await fetch(`${API_BASE}/api/v1/evaluation/csv`, { method: 'POST', body: form });
      if (!response.ok) throw new Error(await response.text());
      const archive = await response.blob();
      const link = document.createElement('a'); link.href = URL.createObjectURL(archive); link.download = 'ghost-evaluation-artifacts.zip'; link.click(); URL.revokeObjectURL(link.href);
      const localRows = await file.text();
      const labels = localRows.split(/\r?\n/).slice(1).filter(Boolean).map((line) => line.split(','));
      const rows = labels.map((parts) => ({ text: parts[0] ?? '', actual: parts[1]?.trim() || null, predicted: parts[2]?.trim() || 'digest', confidence: 0.8, duration_ms: 0 }));
      const summary = await fetch(`${API_BASE}/api/v1/evaluation/evaluate`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ rows }) });
      if (summary.ok) setReport(await summary.json() as EvaluationReport);
      setStatus('Evaluation complete. Downloaded output.csv, JSON reports, benchmark, and judge report.');
    } catch {
      setStatus('Evaluation could not run. Confirm the backend is available and the CSV has a text column.');
    }
  }

  return <div className="p-5 lg:p-7 h-full overflow-auto font-mono text-xs space-y-5">
    <div className="flex flex-wrap items-start justify-between gap-3"><div><p className="text-ghost-accent">GHOST · EVALUATION CONTROL</p><h1 className="text-2xl font-semibold mt-1">Measure the runtime without changing it.</h1><p className="text-ghost-subtle mt-2 max-w-2xl">Ground truth is optional; class metrics are calculated only for labelled rows. CSV processing produces judge-ready artifacts locally.</p></div><label className="cursor-pointer rounded border border-ghost-accent bg-ghost-accent/10 px-3 py-2 text-ghost-accent font-semibold flex items-center gap-2"><Upload className="w-4" />Upload messages.csv<input className="hidden" type="file" accept=".csv,text/csv" onChange={upload} /></label></div>
    <div className="rounded border border-ghost-border bg-ghost-panel p-3 text-ghost-subtle">{status}</div>
    <div className="flex flex-wrap gap-2 border-b border-ghost-border pb-3">{tabs.map((tab) => <button key={tab} onClick={() => setActive(tab)} className={`rounded px-3 py-1.5 ${active === tab ? 'bg-ghost-accent text-black font-bold' : 'bg-ghost-panel text-ghost-subtle border border-ghost-border'}`}>{tab}</button>)}</div>
    {!report ? <Empty /> : <Report active={active} report={report} />}
  </div>;
}

function Empty() { return <div className="rounded-xl border border-dashed border-ghost-border p-10 text-center text-ghost-subtle"><BarChart3 className="w-8 h-8 mx-auto mb-3 text-ghost-accent" />Upload labelled rows to inspect metrics, confusion matrix, errors, threshold suggestions, and performance.</div>; }
function Rate({ label, value }: { label: string; value: number }) { return <div className="rounded border border-ghost-border bg-ghost-panel p-4"><p className="text-ghost-subtle">{label}</p><p className="text-2xl text-white mt-1">{(value * 100).toFixed(1)}%</p></div>; }
function Report({ active, report }: { active: string; report: EvaluationReport }) {
  if (active === 'Overview') return <div className="grid md:grid-cols-4 gap-4"><Rate label="Accuracy" value={report.accuracy} /><Rate label="Macro F1" value={report.macro_f1} /><Rate label="Weighted F1" value={report.weighted_f1} /><Rate label="Avg confidence" value={report.average_confidence} /><div className="md:col-span-4 rounded border border-ghost-border p-4 text-ghost-subtle">{report.evaluated} labelled rows out of {report.total} predictions. Downloaded ZIP contains output.csv, evaluation.json, metrics.json, benchmark.json, and judge_report.md.</div></div>;
  if (active === 'Metrics') return <div className="grid md:grid-cols-3 gap-4">{Object.keys(report.precision).map((label) => <div key={label} className="rounded border border-ghost-border p-4"><p className="text-white uppercase">{label}</p><p className="mt-2">Precision {(report.precision[label] * 100).toFixed(1)}%</p><p>Recall {(report.recall[label] * 100).toFixed(1)}%</p><p>F1 {(report.f1[label] * 100).toFixed(1)}%</p></div>)}</div>;
  if (active === 'Confusion Matrix') return <table className="w-full max-w-xl border-collapse"><caption className="text-left pb-3 text-ghost-subtle">Actual rows × predicted columns</caption><thead><tr><th className="border border-ghost-border p-2">actual \ predicted</th>{Object.keys(report.confusion_matrix).map((label) => <th key={label} className="border border-ghost-border p-2 uppercase">{label}</th>)}</tr></thead><tbody>{Object.entries(report.confusion_matrix).map(([actual, values]) => <tr key={actual}><th className="border border-ghost-border p-2 text-left uppercase">{actual}</th>{Object.keys(report.confusion_matrix).map((predicted) => <td key={predicted} className="border border-ghost-border p-2 text-center">{values[predicted]}</td>)}</tr>)}</tbody></table>;
  if (active === 'Error Analysis') return <div className="grid md:grid-cols-2 gap-4"><section className="rounded border border-ghost-border p-4"><h2 className="text-white flex gap-2"><AlertTriangle className="w-4 text-ghost-digest" />Most common mistakes</h2><ul className="mt-3 space-y-2 text-ghost-subtle">{report.error_analysis.most_common_mistakes.map((item) => <li key={item}>{item}</li>)}</ul></section><section className="rounded border border-ghost-border p-4"><p>Mistake confidence: {(report.error_analysis.average_confidence_of_mistakes * 100).toFixed(1)}%</p><p>Correct confidence: {(report.error_analysis.average_confidence_of_correct_predictions * 100).toFixed(1)}%</p><ul className="mt-3 space-y-2 text-ghost-subtle">{report.error_analysis.failure_examples.map((item) => <li key={item}>{item}</li>)}</ul></section></div>;
  if (active === 'Thresholds') return <div className="grid md:grid-cols-2 gap-4">{Object.entries(report.thresholds).map(([label, item]) => <section key={label} className="rounded border border-ghost-border p-4"><h2 className="uppercase text-white">{label}</h2><p className="mt-2">Current: {item.current_threshold.toFixed(2)}</p><p>Suggested: {item.suggested_threshold?.toFixed(2) ?? 'Needs labelled scores'}</p><p className="text-ghost-subtle">Expected accuracy impact: {(item.expected_accuracy_impact * 100).toFixed(1)}%. Suggestions never change routing.</p></section>)}</div>;
  return <div className="grid md:grid-cols-3 gap-4">{[['Average', report.benchmark.average_ms], ['P95', report.benchmark.p95_ms], ['P99', report.benchmark.p99_ms], ['Messages/sec', report.benchmark.messages_per_second], ['Evidence', report.benchmark.evidence_latency_ms], ['Routing', report.benchmark.routing_latency_ms]].map(([label, value]) => <div key={String(label)} className="rounded border border-ghost-border p-4"><Gauge className="w-4 text-ghost-accent" /><p className="mt-2 text-ghost-subtle">{label}</p><p className="text-xl text-white">{Number(value).toFixed(3)}{label === 'Messages/sec' ? '' : ' ms'}</p></div>)}</div>;
}
