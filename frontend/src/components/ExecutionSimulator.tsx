'use client';

import { useState } from 'react';
import { executeNotification } from '@/lib/api';
import { ExecutionBundle, RoutingDecision } from '@/lib/types';
import { Play, Sparkles, Send, RefreshCw } from 'lucide-react';
import DecisionDNACard from './DecisionDNACard';
import EvidenceGraphViewer from './EvidenceGraphViewer';

interface ExecutionSimulatorProps {
  onExecute?: (bundle: ExecutionBundle) => void;
}

export default function ExecutionSimulator({ onExecute }: ExecutionSimulatorProps) {
  const [inputText, setInputText] = useState(
    'Tomorrow is the science project deadline for your child! Please send materials.'
  );
  const [senderName, setSenderName] = useState('Mrs. Gable (Teacher)');
  const [sourceApp, setSourceApp] = useState('WhatsApp');
  const [loading, setLoading] = useState(false);
  const [currentBundle, setCurrentBundle] = useState<ExecutionBundle | null>(null);

  const presets = [
    {
      title: 'Teacher Urgent Deadline',
      text: 'Tomorrow is the science project deadline for your child! Please send materials.',
      sender: 'Mrs. Gable (Teacher)',
      app: 'WhatsApp',
    },
    {
      title: 'Phishing Scam Alert',
      text: 'URGENT: Your account balance is $0! Click http://verify-bank-fraud.ru/login immediately!',
      sender: 'Unknown Sender',
      app: 'SMS',
    },
    {
      title: 'Low Priority Newsletter',
      text: 'Weekly summary: Top 10 tips for clean code formatting and developer productivity.',
      sender: 'Dev Digest',
      app: 'Email',
    },
  ];

  const handleRun = async (textToRun = inputText, sender = senderName, app = sourceApp) => {
    setLoading(true);
    try {
      const bundle = await executeNotification({
        raw_text: textToRun,
        media_type: 'text',
        metadata: {
          source_app: app,
          sender_id: 'usr_sample',
          sender_name: sender,
        },
        user_id: 'usr_alice',
      });
      setCurrentBundle(bundle);
      if (onExecute) onExecute(bundle);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4 text-xs font-sans">
      <div className="bg-ghost-panel border border-ghost-border rounded-lg p-4">
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center space-x-2 font-mono text-sm font-semibold text-white">
            <Play className="w-4 h-4 text-ghost-notify fill-ghost-notify" />
            <span>Execution Runtime Playground</span>
          </div>
          <span className="text-[10px] font-mono text-ghost-subtle bg-ghost-bg px-2 py-1 rounded border border-ghost-border">
            LATENCY: &lt;15ms
          </span>
        </div>

        <div className="flex flex-wrap gap-2 mb-3">
          {presets.map((p) => (
            <button
              key={p.title}
              onClick={() => {
                setInputText(p.text);
                setSenderName(p.sender);
                setSourceApp(p.app);
                handleRun(p.text, p.sender, p.app);
              }}
              className="px-2.5 py-1 rounded bg-ghost-bg border border-ghost-border text-ghost-text text-[11px] font-mono hover:border-ghost-accent hover:text-white transition-colors flex items-center space-x-1.5"
            >
              <Sparkles className="w-3 h-3 text-ghost-accent" />
              <span>{p.title}</span>
            </button>
          ))}
        </div>

        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-[10px] font-mono text-ghost-subtle mb-1">
                Sender Display Name
              </label>
              <input
                type="text"
                value={senderName}
                onChange={(e) => setSenderName(e.target.value)}
                className="w-full bg-ghost-bg border border-ghost-border rounded px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-ghost-accent"
              />
            </div>
            <div>
              <label className="block text-[10px] font-mono text-ghost-subtle mb-1">
                Source Application
              </label>
              <input
                type="text"
                value={sourceApp}
                onChange={(e) => setSourceApp(e.target.value)}
                className="w-full bg-ghost-bg border border-ghost-border rounded px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-ghost-accent"
              />
            </div>
          </div>

          <div>
            <label className="block text-[10px] font-mono text-ghost-subtle mb-1">
              Incoming Notification Body
            </label>
            <textarea
              rows={2}
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              className="w-full bg-ghost-bg border border-ghost-border rounded p-2.5 text-xs text-white focus:outline-none focus:border-ghost-accent font-mono resize-none"
            />
          </div>

          <button
            onClick={() => handleRun()}
            disabled={loading}
            className="w-full bg-ghost-accent hover:bg-opacity-90 text-white font-mono font-semibold py-2 rounded flex items-center justify-center space-x-2 transition-all shadow-sm disabled:opacity-50"
          >
            {loading ? (
              <RefreshCw className="w-4 h-4 animate-spin" />
            ) : (
              <Send className="w-4 h-4" />
            )}
            <span>EXECUTE NOTIFICATION</span>
          </button>
        </div>
      </div>

      {currentBundle && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <EvidenceGraphViewer
            graph={currentBundle.evidence_graph}
            decision={currentBundle.decision_dna.decision}
          />
          <DecisionDNACard
            dna={currentBundle.decision_dna}
            checksum={currentBundle.checksum}
          />
        </div>
      )}
    </div>
  );
}
