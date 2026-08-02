'use client';

import { DecisionDNA } from '@/lib/types';
import { Dna, ShieldCheck, AlertTriangle, Clock, Layers, Hash } from 'lucide-react';

interface DecisionDNACardProps {
  dna: DecisionDNA;
  checksum?: string;
}

export default function DecisionDNACard({ dna, checksum }: DecisionDNACardProps) {
  const getBadgeStyle = (decision: string) => {
    switch (decision) {
      case 'notify':
        return 'bg-ghost-notify/15 text-ghost-notify border-ghost-notify/40';
      case 'digest':
        return 'bg-ghost-digest/15 text-ghost-digest border-ghost-digest/40';
      case 'mute':
        return 'bg-ghost-mute/15 text-ghost-mute border-ghost-mute/40';
      default:
        return 'bg-ghost-border text-ghost-subtle border-ghost-border';
    }
  };

  const metrics = [
    { label: 'Confidence', value: dna.confidence, color: 'bg-ghost-accent' },
    { label: 'Urgency', value: dna.urgency, color: 'bg-amber-500' },
    { label: 'Trust Score', value: dna.trust, color: 'bg-emerald-500' },
    { label: 'Risk Score', value: dna.risk, color: 'bg-rose-500' },
    { label: 'Personal Relevance', value: dna.personal_relevance, color: 'bg-blue-500' },
    { label: 'Attention Cost', value: dna.attention_cost, color: 'bg-purple-500' },
    { label: 'Delay Cost', value: dna.delay_cost, color: 'bg-orange-500' },
  ];

  return (
    <div className="bg-ghost-panel border border-ghost-border rounded-lg p-4 text-xs font-mono select-none">
      <div className="flex items-center justify-between pb-3 border-b border-ghost-border">
        <div className="flex items-center space-x-2">
          <Dna className="w-4 h-4 text-ghost-accent" />
          <span className="font-bold text-sm text-white tracking-wider">DECISION DNA</span>
        </div>
        <div
          className={`px-3 py-1 rounded text-xs font-bold uppercase tracking-widest border ${getBadgeStyle(
            dna.decision
          )}`}
        >
          {dna.decision}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 my-4">
        {metrics.map((m) => (
          <div key={m.label} className="bg-ghost-bg p-2 rounded border border-ghost-border">
            <div className="flex justify-between text-[10px] text-ghost-subtle mb-1">
              <span>{m.label}</span>
              <span className="font-bold text-white">{(m.value * 100).toFixed(0)}%</span>
            </div>
            <div className="h-1.5 w-full bg-ghost-border rounded-full overflow-hidden">
              <div
                className={`h-full ${m.color} transition-all duration-500`}
                style={{ width: `${m.value * 100}%` }}
              />
            </div>
          </div>
        ))}
      </div>

      <div className="space-y-2 pt-2 border-t border-ghost-border text-[11px]">
        <div className="flex items-center justify-between text-ghost-subtle">
          <span className="flex items-center space-x-1.5">
            <Layers className="w-3.5 h-3.5 text-ghost-accent" />
            <span>Mounted Contexts:</span>
          </span>
          <span className="text-ghost-text">{dna.context_objects_used.join(', ') || 'user.profile'}</span>
        </div>

        <div className="flex items-center justify-between text-ghost-subtle">
          <span className="flex items-center space-x-1.5">
            <Hash className="w-3.5 h-3.5 text-ghost-accent" />
            <span>Execution Hash:</span>
          </span>
          <span className="text-ghost-accent font-mono text-[10px] truncate max-w-[200px]" title={dna.execution_hash}>
            {dna.execution_hash.slice(0, 18)}...
          </span>
        </div>

        {checksum && (
          <div className="flex items-center justify-between text-ghost-subtle">
            <span className="flex items-center space-x-1.5">
              <ShieldCheck className="w-3.5 h-3.5 text-ghost-notify" />
              <span>Bundle Checksum:</span>
            </span>
            <span className="text-ghost-notify font-mono text-[10px] truncate max-w-[200px]" title={checksum}>
              {checksum.slice(0, 18)}...
            </span>
          </div>
        )}
      </div>
    </div>
  );
}
