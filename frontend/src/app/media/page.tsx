'use client';

import { useState } from 'react';
import { FileSearch, Hash, Loader2 } from 'lucide-react';

type ParsedMessage = {
  normalized_text: string;
  ocr_text: string;
  speech_text: string;
  checksum: string;
  metadata: { mime_type?: string; file_size?: number; file_hash?: string };
  processing_reports: Array<{ processor: string; duration_ms: number; warnings: string[] }>;
};

export default function MediaExplorerPage() {
  const [text, setText] = useState('School Science Fair Tomorrow 9 AM');
  const [result, setResult] = useState<ParsedMessage | null>(null);
  const [loading, setLoading] = useState(false);

  async function inspect() {
    setLoading(true);
    try {
      const response = await fetch('http://localhost:8000/api/v1/media/text', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }),
      });
      setResult(await response.json());
    } finally { setLoading(false); }
  }

  return <div className="p-6 max-w-5xl mx-auto w-full space-y-6">
    <div><p className="font-mono text-xs text-ghost-accent">PHASE 2 · PERCEPTION ONLY</p><h1 className="text-2xl font-semibold">Media Explorer</h1></div>
    <div className="rounded-lg border border-ghost-border bg-ghost-panel p-4 space-y-3">
      <textarea value={text} onChange={(event) => setText(event.target.value)} className="w-full min-h-24 rounded bg-ghost-bg border border-ghost-border p-3 text-sm" />
      <button onClick={inspect} disabled={loading} className="inline-flex items-center gap-2 rounded bg-ghost-accent px-3 py-2 text-sm text-black font-medium">{loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <FileSearch className="w-4 h-4" />} Parse message</button>
    </div>
    {result && <div className="grid md:grid-cols-2 gap-4">
      <Panel title="Normalized text" value={result.normalized_text} /><Panel title="OCR text" value={result.ocr_text || '—'} /><Panel title="Transcript" value={result.speech_text || '—'} />
      <section className="rounded-lg border border-ghost-border bg-ghost-panel p-4"><h2 className="font-medium flex gap-2 items-center"><Hash className="w-4 h-4" />Checksum</h2><p className="mt-3 break-all font-mono text-xs text-ghost-subtle">{result.checksum}</p><pre className="mt-3 text-xs text-ghost-subtle">{JSON.stringify(result.metadata, null, 2)}</pre></section>
      <section className="md:col-span-2 rounded-lg border border-ghost-border bg-ghost-panel p-4"><h2 className="font-medium">Processing timeline</h2>{result.processing_reports.map((item) => <div key={item.processor} className="flex justify-between py-2 border-b border-ghost-border text-sm"><span>{item.processor}{item.warnings.length ? ` · ${item.warnings.join(', ')}` : ''}</span><span className="font-mono text-ghost-subtle">{item.duration_ms} ms</span></div>)}</section>
    </div>}
  </div>;
}

function Panel({ title, value }: { title: string; value: string }) { return <section className="rounded-lg border border-ghost-border bg-ghost-panel p-4"><h2 className="font-medium">{title}</h2><p className="mt-3 whitespace-pre-wrap text-sm text-ghost-subtle">{value}</p></section>; }
