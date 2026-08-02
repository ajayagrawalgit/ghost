'use client';

import { useState } from 'react';
import { Network } from 'lucide-react';

export default function EvidenceExplorerPage() {
  const [text, setText] = useState('Tomorrow pay invoice INV-1234 of $25. OTP required.');
  const [graph, setGraph] = useState<Record<string, unknown> | null>(null);
  async function extract() {
    const response = await fetch('http://localhost:8000/api/v1/evidence/extract', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message_id: 'explorer', conversation_id: 'explorer', sender_id: 'demo', receiver_id: 'user', timestamp: '2026-08-01T00:00:00Z', message_type: 'text', language: { code: 'en', confidence: 1 }, normalized_text: text }) });
    setGraph(await response.json());
  }
  return <div className="p-6 max-w-5xl mx-auto w-full space-y-5"><div><p className="font-mono text-xs text-ghost-accent">PHASE 3 · FACT EXTRACTION ONLY</p><h1 className="text-2xl font-semibold">Evidence Explorer</h1></div><textarea className="w-full min-h-24 p-3 rounded bg-ghost-panel border border-ghost-border" value={text} onChange={(event) => setText(event.target.value)} /><button className="inline-flex gap-2 items-center rounded bg-ghost-accent text-black px-3 py-2 font-medium" onClick={extract}><Network className="w-4 h-4" />Extract evidence</button>{graph && <pre className="overflow-auto rounded border border-ghost-border bg-ghost-panel p-4 text-xs text-ghost-subtle">{JSON.stringify(graph, null, 2)}</pre>}</div>;
}
