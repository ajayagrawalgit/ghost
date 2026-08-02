'use client';

import React, { useMemo } from 'react';
import {
  ReactFlow,
  Background,
  Controls,
  Node,
  Edge,
  MarkerType,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { EvidenceGraph, RoutingDecision } from '@/lib/types';

interface EvidenceGraphViewerProps {
  graph: EvidenceGraph;
  decision?: RoutingDecision;
}

export default function EvidenceGraphViewer({
  graph,
  decision = 'notify',
}: EvidenceGraphViewerProps) {
  const { initialNodes, initialEdges } = useMemo(() => {
    if (!graph || graph.nodes.length === 0) {
      return {
        initialNodes: [
          {
            id: 'n1',
            position: { x: 50, y: 100 },
            data: { label: 'Teacher (Mrs. Gable)' },
            style: { background: '#181a1f', color: '#fff', border: '1px solid #5e6ad2', borderRadius: '6px', fontSize: '11px', padding: '8px' },
          },
          {
            id: 'n2',
            position: { x: 220, y: 50 },
            data: { label: 'Trust (0.96)' },
            style: { background: '#181a1f', color: '#10b981', border: '1px solid #10b981', borderRadius: '6px', fontSize: '11px', padding: '8px' },
          },
          {
            id: 'n3',
            position: { x: 220, y: 150 },
            data: { label: 'Deadline (Tomorrow)' },
            style: { background: '#181a1f', color: '#f59e0b', border: '1px solid #f59e0b', borderRadius: '6px', fontSize: '11px', padding: '8px' },
          },
          {
            id: 'n4',
            position: { x: 400, y: 100 },
            data: { label: 'Child Mention (Science Project)' },
            style: { background: '#181a1f', color: '#3b82f6', border: '1px solid #3b82f6', borderRadius: '6px', fontSize: '11px', padding: '8px' },
          },
          {
            id: 'n5',
            position: { x: 600, y: 100 },
            data: { label: `Decision: ${decision.toUpperCase()}` },
            style: { background: '#10b981', color: '#000', fontWeight: 'bold', border: '1px solid #10b981', borderRadius: '6px', fontSize: '12px', padding: '10px' },
          },
        ],
        initialEdges: [
          { id: 'e1-2', source: 'n1', target: 'n2', label: 'TRUSTS', animated: true, style: { stroke: '#10b981' } },
          { id: 'e1-3', source: 'n1', target: 'n3', label: 'SPECIFIES', animated: true, style: { stroke: '#f59e0b' } },
          { id: 'e3-4', source: 'n3', target: 'n4', label: 'REFERS_TO', animated: true, style: { stroke: '#3b82f6' } },
          { id: 'e4-5', source: 'n4', target: 'n5', label: 'COMPILES_TO', animated: true, style: { stroke: '#10b981', strokeWidth: 2 } },
        ],
      };
    }

    const nodes: Node[] = graph.nodes.map((n, index) => {
      let borderColor = '#262930';
      let textColor = '#ededf0';
      if (n.node_type === 'Sender') borderColor = '#5e6ad2';
      if (n.node_type === 'Trust') textColor = '#10b981';
      if (n.node_type === 'Deadline') textColor = '#f59e0b';

      return {
        id: n.id,
        position: { x: (index % 3) * 200 + 50, y: Math.floor(index / 3) * 90 + 50 },
        data: { label: `${n.label} (${n.node_type})` },
        style: {
          background: '#181a1f',
          color: textColor,
          border: `1px solid ${borderColor}`,
          borderRadius: '6px',
          fontSize: '11px',
          padding: '8px',
          fontFamily: 'monospace',
        },
      };
    });

    // Add Decision Node
    const decisionNodeId = 'node_decision_outcome';
    nodes.push({
      id: decisionNodeId,
      position: { x: 620, y: 100 },
      data: { label: `Decision: ${decision.toUpperCase()}` },
      style: {
        background: decision === 'notify' ? '#10b981' : decision === 'digest' ? '#f59e0b' : '#ef4444',
        color: '#000',
        fontWeight: 'bold',
        borderRadius: '6px',
        fontSize: '12px',
        padding: '10px',
        fontFamily: 'monospace',
      },
    });

    const edges: Edge[] = graph.edges.map((e, idx) => ({
      id: `edge_${idx}`,
      source: e.source_id,
      target: e.target_id,
      label: e.relation,
      animated: true,
      style: { stroke: '#5e6ad2', strokeWidth: 1.5 },
      markerEnd: { type: MarkerType.ArrowClosed, color: '#5e6ad2' },
    }));

    if (nodes.length > 1) {
      const lastNode = nodes[nodes.length - 2];
      edges.push({
        id: 'edge_final_decision',
        source: lastNode.id,
        target: decisionNodeId,
        label: 'COMPILES_TO',
        animated: true,
        style: { stroke: decision === 'notify' ? '#10b981' : '#f59e0b', strokeWidth: 2 },
      });
    }

    return { initialNodes: nodes, initialEdges: edges };
  }, [graph, decision]);

  return (
    <div className="w-full h-72 bg-ghost-bg border border-ghost-border rounded-lg relative overflow-hidden">
      <div className="absolute top-2 left-3 z-10 font-mono text-[10px] text-ghost-subtle bg-ghost-panel px-2 py-1 rounded border border-ghost-border flex items-center space-x-1.5">
        <span className="w-2 h-2 rounded-full bg-ghost-accent animate-pulse" />
        <span>EVIDENCE GRAPH (EXPOSES FACTS, NEVER MODEL CHAIN-OF-THOUGHT)</span>
      </div>
      <ReactFlow
        nodes={initialNodes}
        edges={initialEdges}
        fitView
        proOptions={{ hideAttribution: true }}
      >
        <Background color="#262930" gap={16} size={1} />
        <Controls style={{ background: '#121316', border: '1px solid #262930', fill: '#fff' }} />
      </ReactFlow>
    </div>
  );
}
