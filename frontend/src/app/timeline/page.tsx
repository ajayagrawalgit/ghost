'use client';

import { useState, useEffect } from 'react';
import Sidebar from '@/components/Sidebar';
import { executeNotification } from '@/lib/api';
import { ExecutionBundle } from '@/lib/types';
import { Activity, Clock, ShieldCheck, Cpu, CheckCircle } from 'lucide-react';

export default function TimelinePage() {
  const [bundle, setBundle] = useState<ExecutionBundle | null>(null);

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

  return (
    <div className="flex-1 flex overflow-hidden">
      <Sidebar />
      <div className="flex-1 p-6 overflow-y-auto space-y-6">
        <div className="flex items-center justify-between pb-3 border-b border-ghost-border">
          <div className="flex items-center space-x-2 font-mono text-sm font-bold text-white">
            <Activity className="w-4 h-4 text-ghost-accent" />
            <span>EXECUTION TIMELINE TRACER</span>
          </div>
          {bundle && (
            <span className="font-mono text-xs text-ghost-notify bg-ghost-notify/10 px-2.5 py-1 rounded border border-ghost-notify/30">
              TOTAL LATENCY: {bundle.timeline.total_duration_ms.toFixed(2)} ms
            </span>
          )}
        </div>

        {bundle && (
          <div className="space-y-4 font-mono text-xs">
            <div className="bg-ghost-panel border border-ghost-border rounded-lg p-4 grid grid-cols-2 md:grid-cols-4 gap-4">
              <div>
                <span className="text-[10px] text-ghost-subtle block">EXECUTION ID</span>
                <span className="text-white font-bold">{bundle.execution_id}</span>
              </div>
              <div>
                <span className="text-[10px] text-ghost-subtle block">CORRELATION ID</span>
                <span className="text-ghost-accent">{bundle.timeline.correlation_id}</span>
              </div>
              <div>
                <span className="text-[10px] text-ghost-subtle block">DECISION OUTCOME</span>
                <span className="text-ghost-notify uppercase font-bold">{bundle.decision_dna.decision}</span>
              </div>
              <div>
                <span className="text-[10px] text-ghost-subtle block">STEPS LOGGED</span>
                <span className="text-white">{bundle.timeline.events.length} STAGES</span>
              </div>
            </div>

            <div className="bg-ghost-panel border border-ghost-border rounded-lg p-4">
              <h3 className="text-xs font-bold text-white mb-4 uppercase tracking-wider">
                Stage Execution Waterfall
              </h3>
              <div className="space-y-3">
                {bundle.timeline.events.map((evt, idx) => (
                  <div key={evt.event_id} className="bg-ghost-bg border border-ghost-border rounded p-3">
                    <div className="flex items-center justify-between mb-1.5">
                      <div className="flex items-center space-x-2">
                        <CheckCircle className="w-3.5 h-3.5 text-ghost-notify" />
                        <span className="font-bold text-white">
                          {idx + 1}. {evt.stage.toUpperCase()}
                        </span>
                      </div>
                      <span className="text-ghost-subtle text-[10px]">{evt.duration_ms} ms</span>
                    </div>
                    <div className="flex justify-between text-[10px] text-ghost-subtle">
                      <span>Component: {evt.component}</span>
                      <span>ID: {evt.event_id}</span>
                    </div>
                    <div className="mt-2 h-1 bg-ghost-border rounded-full overflow-hidden">
                      <div
                        className="h-full bg-ghost-accent"
                        style={{ width: `${Math.min(100, (evt.duration_ms / (bundle.timeline.total_duration_ms || 1)) * 100)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
