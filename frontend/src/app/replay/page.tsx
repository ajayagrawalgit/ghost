'use client';

import { useState, useEffect } from 'react';
import Sidebar from '@/components/Sidebar';
import { executeNotification, replayExecution } from '@/lib/api';
import { ExecutionBundle, DecisionDNA } from '@/lib/types';
import { RotateCcw, ShieldCheck, Cpu, RefreshCw, CheckCircle2 } from 'lucide-react';
import DecisionDNACard from '@/components/DecisionDNACard';

export default function ReplayPage() {
  const [bundle, setBundle] = useState<ExecutionBundle | null>(null);
  const [replayedDNA, setReplayedDNA] = useState<DecisionDNA | null>(null);
  const [replaying, setReplaying] = useState(false);

  useEffect(() => {
    executeNotification({
      raw_text: 'Urgent science project materials due tomorrow!',
      media_type: 'text',
      metadata: {
        source_app: 'WhatsApp',
        sender_id: 'usr_teacher',
        sender_name: 'Mrs. Gable (Teacher)',
      },
      user_id: 'usr_alice',
    }).then(setBundle);
  }, []);

  const handleReplay = async () => {
    if (!bundle) return;
    setReplaying(true);
    try {
      const dna = await replayExecution(bundle);
      setReplayedDNA(dna);
    } finally {
      setReplaying(false);
    }
  };

  return (
    <div className="flex-1 flex overflow-hidden">
      <Sidebar />
      <div className="flex-1 p-6 overflow-y-auto space-y-6">
        <div className="flex items-center justify-between pb-3 border-b border-ghost-border">
          <div className="flex items-center space-x-2 font-mono text-sm font-bold text-white">
            <RotateCcw className="w-4 h-4 text-ghost-accent" />
            <span>ZERO-LLM DETERMINISTIC REPLAY ENGINE</span>
          </div>
          <button
            onClick={handleReplay}
            disabled={replaying || !bundle}
            className="px-3 py-1.5 rounded bg-ghost-accent text-white font-mono text-xs font-semibold flex items-center space-x-2 hover:bg-opacity-90 transition-colors disabled:opacity-50"
          >
            {replaying ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <RotateCcw className="w-3.5 h-3.5" />}
            <span>REPLAY EXECUTION BUNDLE</span>
          </button>
        </div>

        <div className="bg-ghost-panel border border-ghost-border rounded-lg p-4 font-mono text-xs space-y-2">
          <div className="flex items-center space-x-2 text-ghost-notify">
            <ShieldCheck className="w-4 h-4" />
            <span className="font-bold uppercase">REPLAY GUARANTEE</span>
          </div>
          <p className="text-ghost-subtle">
            Every execution bundle can be replayed offline without invoking any model inference. Replay re-runs policy rules and decision compiler directly over extracted evidence.
          </p>
        </div>

        {bundle && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div>
              <h3 className="font-mono text-xs font-bold text-ghost-subtle uppercase mb-2">Original Execution DNA</h3>
              <DecisionDNACard dna={bundle.decision_dna} checksum={bundle.checksum} />
            </div>

            <div>
              <h3 className="font-mono text-xs font-bold text-ghost-subtle uppercase mb-2">Replayed Execution DNA</h3>
              {replayedDNA ? (
                <DecisionDNACard dna={replayedDNA} checksum={bundle.checksum} />
              ) : (
                <div className="bg-ghost-panel border border-ghost-border border-dashed rounded-lg p-8 text-center text-ghost-subtle font-mono text-xs">
                  Click &quot;REPLAY EXECUTION BUNDLE&quot; to verify deterministic output match.
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
