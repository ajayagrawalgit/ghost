'use client';

import { useState, useEffect } from 'react';
import Sidebar from '@/components/Sidebar';
import { fetchAnalytics } from '@/lib/api';
import { AnalyticsMetrics } from '@/lib/types';
import { BarChart3, ShieldAlert, CheckCircle, PieChart, Activity } from 'lucide-react';

export default function AnalyticsPage() {
  const [metrics, setMetrics] = useState<AnalyticsMetrics | null>(null);

  useEffect(() => {
    fetchAnalytics().then(setMetrics);
  }, []);

  return (
    <div className="flex-1 flex overflow-hidden">
      <Sidebar />
      <div className="flex-1 p-6 overflow-y-auto space-y-6 font-mono text-xs">
        <div className="flex items-center justify-between pb-3 border-b border-ghost-border">
          <div className="flex items-center space-x-2 text-sm font-bold text-white">
            <BarChart3 className="w-4 h-4 text-ghost-accent" />
            <span>RUNTIME ANALYTICS & SCAM TELEMETRY</span>
          </div>
        </div>

        {metrics && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <div className="bg-ghost-panel border border-ghost-border p-4 rounded-lg">
                <span className="text-[10px] text-ghost-subtle block">TOTAL EXECUTIONS</span>
                <span className="text-2xl font-bold text-white">{metrics.total_executions}</span>
              </div>
              <div className="bg-ghost-panel border border-ghost-border p-4 rounded-lg">
                <span className="text-[10px] text-ghost-notify block">NOTIFY RATE</span>
                <span className="text-2xl font-bold text-ghost-notify">{(metrics.notify_rate * 100).toFixed(1)}%</span>
              </div>
              <div className="bg-ghost-panel border border-ghost-border p-4 rounded-lg">
                <span className="text-[10px] text-ghost-digest block">DIGEST RATE</span>
                <span className="text-2xl font-bold text-ghost-digest">{(metrics.digest_rate * 100).toFixed(1)}%</span>
              </div>
              <div className="bg-ghost-panel border border-ghost-border p-4 rounded-lg">
                <span className="text-[10px] text-ghost-mute block">MUTE RATE</span>
                <span className="text-2xl font-bold text-ghost-mute">{(metrics.mute_rate * 100).toFixed(1)}%</span>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div className="bg-ghost-panel border border-ghost-border p-4 rounded-lg space-y-3">
                <h3 className="font-bold text-white text-xs uppercase flex items-center space-x-2">
                  <PieChart className="w-4 h-4 text-ghost-accent" />
                  <span>Top Mounted Context Objects</span>
                </h3>
                <div className="space-y-2">
                  {metrics.top_context_objects.map((obj) => (
                    <div key={obj} className="bg-ghost-bg p-2 rounded border border-ghost-border flex justify-between">
                      <span className="text-ghost-text">{obj}</span>
                      <span className="text-ghost-accent font-bold">MOUNTED</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="bg-ghost-panel border border-ghost-border p-4 rounded-lg space-y-3">
                <h3 className="font-bold text-white text-xs uppercase flex items-center space-x-2">
                  <ShieldAlert className="w-4 h-4 text-ghost-mute" />
                  <span>Top Flagged Risk Signals</span>
                </h3>
                <div className="space-y-2">
                  {metrics.top_scam_signals.map((sig) => (
                    <div key={sig} className="bg-ghost-bg p-2 rounded border border-ghost-border flex justify-between">
                      <span className="text-ghost-text">{sig}</span>
                      <span className="text-ghost-mute font-bold">BLOCKED</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
