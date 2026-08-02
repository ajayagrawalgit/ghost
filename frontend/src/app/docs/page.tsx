'use client';

import Sidebar from '@/components/Sidebar';
import { BookOpen, Cpu, ShieldCheck, Lock, Layers } from 'lucide-react';

export default function DocsPage() {
  return (
    <div className="flex-1 flex overflow-hidden">
      <Sidebar />
      <div className="flex-1 p-6 overflow-y-auto space-y-6 font-sans text-xs">
        <div className="flex items-center space-x-2 font-mono text-sm font-bold text-white pb-3 border-b border-ghost-border">
          <BookOpen className="w-4 h-4 text-ghost-accent" />
          <span>GHOST EXECUTION RUNTIME SPECIFICATION</span>
        </div>

        <div className="space-y-4">
          <div className="bg-ghost-panel border border-ghost-border p-5 rounded-lg space-y-3 font-mono">
            <h2 className="text-sm font-bold text-ghost-accent">Core Philosophy</h2>
            <p className="text-ghost-subtle leading-relaxed">
              Traditional notification AI projects ask an LLM &quot;Should I notify?&quot;. Ghost never asks that.
              Ghost extracts facts, mounts selective context objects, evaluates deterministic policy rules,
              and compiles a Decision DNA cryptographic record.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 font-mono">
            <div className="bg-ghost-panel border border-ghost-border p-4 rounded-lg space-y-2">
              <div className="flex items-center space-x-2 text-white font-bold">
                <Lock className="w-4 h-4 text-ghost-notify" />
                <span>Golden Rule</span>
              </div>
              <p className="text-ghost-subtle text-[11px]">
                The model never chooses NOTIFY, DIGEST, or MUTE. The model only extracts evidence. Ghost computes the decision.
              </p>
            </div>

            <div className="bg-ghost-panel border border-ghost-border p-4 rounded-lg space-y-2">
              <div className="flex items-center space-x-2 text-white font-bold">
                <Layers className="w-4 h-4 text-ghost-accent" />
                <span>Context Mount Engine</span>
              </div>
              <p className="text-ghost-subtle text-[11px]">
                Ghost never mounts all user data into execution context. Context Mount Engine selects only relevant objects.
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
