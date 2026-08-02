'use client';

import {
  FileText,
  Network,
  Database,
  Layers,
  ShieldAlert,
  UserCheck,
  CheckSquare,
  Cpu,
  Lock,
} from 'lucide-react';

interface SidebarProps {
  activeStage?: string;
}

export default function Sidebar({ activeStage }: SidebarProps) {
  const stages = [
    { id: 'media_normalization', label: '1. Media Understanding', icon: FileText, desc: 'OCR & STT Normalization' },
    { id: 'evidence_extraction', label: '2. Evidence Extraction', icon: Network, desc: 'Facts, Deadlines & Entities' },
    { id: 'context_mounting', label: '3. Context Resolver & Mount', icon: Layers, desc: 'Selective Context Objects' },
    { id: 'safety_evaluation', label: '4. Safety Engine', icon: ShieldAlert, desc: 'Spam, Scam & Spoof Check' },
    { id: 'personalization_evaluation', label: '5. Personalization Engine', icon: UserCheck, desc: 'Relationship & Importance' },
    { id: 'policy_evaluation', label: '6. Policy Engine', icon: CheckSquare, desc: 'Deterministic Rules' },
    { id: 'decision_compilation', label: '7. Decision Compiler', icon: Cpu, desc: 'Compiles Decision DNA' },
  ];

  return (
    <aside className="w-64 border-r border-ghost-border bg-ghost-surface flex flex-col justify-between text-xs select-none">
      <div className="p-3">
        <div className="flex items-center justify-between mb-3 px-2">
          <span className="font-mono text-[11px] font-semibold text-ghost-subtle uppercase tracking-wider">
            Pipeline Stages
          </span>
          <span className="text-[10px] px-1.5 py-0.5 rounded bg-ghost-bg border border-ghost-border text-ghost-subtle font-mono">
            7 STAGES
          </span>
        </div>

        <div className="space-y-1">
          {stages.map((st) => {
            const Icon = st.icon;
            const isCurrent = activeStage === st.id;
            return (
              <div
                key={st.id}
                className={`p-2.5 rounded border transition-all ${
                  isCurrent
                    ? 'bg-ghost-panel border-ghost-accent/50 text-white shadow-sm'
                    : 'bg-ghost-surface border-transparent text-ghost-subtle hover:text-ghost-text hover:bg-ghost-hover'
                }`}
              >
                <div className="flex items-center space-x-2.5">
                  <Icon className={`w-4 h-4 shrink-0 ${isCurrent ? 'text-ghost-accent' : 'text-ghost-subtle'}`} />
                  <div className="overflow-hidden">
                    <p className={`font-medium truncate text-[11px] ${isCurrent ? 'text-white' : 'text-ghost-text'}`}>
                      {st.label}
                    </p>
                    <p className="text-[10px] text-ghost-subtle truncate">{st.desc}</p>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      <div className="p-3 border-t border-ghost-border bg-ghost-bg/50">
        <div className="p-2.5 rounded bg-ghost-panel border border-ghost-border flex items-start space-x-2 text-[10px] text-ghost-subtle font-mono">
          <Lock className="w-3.5 h-3.5 text-ghost-notify shrink-0 mt-0.5" />
          <div>
            <p className="text-ghost-text font-semibold">Zero-LLM Decision Rule</p>
            <p className="mt-0.5 text-ghost-subtle">
              Model extracts facts. Ghost computes decision deterministically.
            </p>
          </div>
        </div>
      </div>
    </aside>
  );
}
