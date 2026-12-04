import React from 'react';
import { Terminal, Wrench } from 'lucide-react';
import { formatTimestamp } from '../utils/formatters';

export function AgentTracePanel({ logs = [], runId, modeUsed }) {
  if (!logs.length) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-8 text-center text-sm text-slate-400">
        No execution trace yet. Run the 3-Agent Optimizer to inspect LangGraph state transitions and tool calls.
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/80 overflow-hidden">
      <div className="px-5 py-4 border-b border-slate-800 flex items-center justify-between flex-wrap gap-2">
        <div className="flex items-center gap-2">
          <Terminal className="h-4 w-4 text-indigo-400" />
          <h3 className="text-sm font-semibold text-white">
            LangGraph Shared-State Execution Trace
          </h3>
        </div>
        <div className="flex items-center gap-2 text-xs font-mono text-slate-400">
          <span>Run: {runId}</span>
          <span>&bull;</span>
          <span>Mode: {modeUsed}</span>
        </div>
      </div>

      <div className="p-5 space-y-4">
        {logs.map((event, idx) => (
          <div
            key={`${event.timestamp}-${idx}`}
            className="relative pl-6 pb-4 border-l border-slate-700 last:border-l-0 last:pb-0"
          >
            <span className="absolute -left-1.5 top-1 h-3 w-3 rounded-full bg-indigo-500 ring-4 ring-slate-900" />
            <div className="rounded-xl border border-slate-800 bg-slate-950/80 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="px-2 py-0.5 rounded text-xs font-semibold bg-indigo-500/15 text-indigo-300 border border-indigo-500/30">
                    {event.agent}
                  </span>
                  <span className="text-xs font-semibold text-white">{event.step}</span>
                </div>
                <span className="text-[11px] font-mono text-slate-500">
                  {formatTimestamp(event.timestamp)}
                </span>
              </div>

              <p className="mt-2 text-xs text-slate-300 leading-relaxed">{event.summary}</p>

              {event.tool_used && (
                <div className="mt-2 inline-flex items-center gap-1.5 px-2 py-0.5 rounded bg-slate-900 border border-slate-800 text-[11px] font-mono text-cyan-300">
                  <Wrench className="h-3 w-3" />
                  {event.tool_used}
                </div>
              )}

              {event.details && Object.keys(event.details).length > 0 && (
                <pre className="mt-2.5 p-2.5 rounded-lg bg-slate-900/90 border border-slate-800/80 text-[11px] font-mono text-slate-400 overflow-x-auto">
                  {JSON.stringify(event.details, null, 2)}
                </pre>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
