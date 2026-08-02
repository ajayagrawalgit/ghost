'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { ShieldCheck, Activity, Cpu, RotateCcw, BarChart3, BookOpen, ScanSearch, Network, MonitorPlay, ClipboardCheck } from 'lucide-react';

export default function Header() {
  const pathname = usePathname();

  const navItems = [
    { href: '/', label: 'Runtime Playground', icon: Cpu },
    { href: '/mission-control', label: 'Mission Control', icon: MonitorPlay },
    { href: '/media', label: 'Media Explorer', icon: ScanSearch },
    { href: '/evidence', label: 'Evidence Explorer', icon: Network },
    { href: '/timeline', label: 'Timeline Tracer', icon: Activity },
    { href: '/replay', label: 'Replay Engine', icon: RotateCcw },
    { href: '/analytics', label: 'Analytics', icon: BarChart3 },
    { href: '/evaluation', label: 'Evaluation', icon: ClipboardCheck },
    { href: '/docs', label: 'Architecture Docs', icon: BookOpen },
  ];

  return (
    <header className="h-14 border-b border-ghost-border bg-ghost-surface px-4 flex items-center justify-between text-xs tracking-tight">
      <div className="flex items-center space-x-6">
        <Link href="/" className="flex items-center space-x-2.5 group">
          <div className="w-7 h-7 rounded bg-ghost-panel border border-ghost-border flex items-center justify-center font-mono font-bold text-ghost-accent group-hover:border-ghost-accent transition-colors">
            👻
          </div>
          <div>
            <div className="font-bold text-sm tracking-tight text-white flex items-center space-x-2">
              <span>GHOST</span>
              <span className="text-[10px] px-1.5 py-0.5 rounded bg-ghost-accent/20 text-ghost-accent border border-ghost-accent/30 font-mono">
                RUNTIME v1.0
              </span>
            </div>
            <p className="text-[10px] text-ghost-subtle hidden sm:block">
              Every notification is executed before it is delivered
            </p>
          </div>
        </Link>

        <nav className="hidden md:flex items-center space-x-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`px-3 py-1.5 rounded flex items-center space-x-2 transition-colors ${
                  isActive
                    ? 'bg-ghost-panel text-white font-medium border border-ghost-border'
                    : 'text-ghost-subtle hover:text-ghost-text hover:bg-ghost-hover'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="flex items-center space-x-3 font-mono text-[11px]">
        <div className="flex items-center space-x-1.5 text-ghost-notify bg-ghost-notify/10 px-2.5 py-1 rounded border border-ghost-notify/20">
          <ShieldCheck className="w-3.5 h-3.5" />
          <span>DETERMINISTIC EVALUATION ACTIVE</span>
        </div>
      </div>
    </header>
  );
}
