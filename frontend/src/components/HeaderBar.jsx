import React, { useRef } from 'react';
import {
  Cpu,
  Download,
  Play,
  RefreshCw,
  RotateCcw,
  Upload,
  ShieldCheck,
} from 'lucide-react';

export function HeaderBar({
  health,
  isRunning,
  skuCount,
  onRunOptimizer,
  onUploadFile,
  onResetDefault,
  templateUrl,
}) {
  const fileInputRef = useRef(null);

  const resolvedMode = health?.resolved_mode || 'mock';
  const modeLabel =
    resolvedMode === 'mock'
      ? 'Deterministic Mock-LLM Mode'
      : resolvedMode === 'gemini'
        ? 'Gemini Live Agent Mode'
        : 'OpenAI Live Agent Mode';

  const handleFileChange = (event) => {
    const file = event.target.files?.[0];
    if (file) {
      onUploadFile(file);
      event.target.value = '';
    }
  };

  return (
    <header className="border-b border-slate-800/90 bg-slate-900/90 backdrop-blur sticky top-0 z-30">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-3.5 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
        <div className="flex items-center gap-3.5">
          <div className="h-10 w-10 rounded-xl bg-gradient-to-br from-indigo-500 to-cyan-500 flex items-center justify-center shadow-lg shadow-indigo-500/20">
            <Cpu className="h-5 w-5 text-white" />
          </div>
          <div>
            <div className="flex items-center gap-2.5 flex-wrap">
              <h1 className="text-lg font-bold tracking-tight text-white">
                ChainPulse AI
              </h1>
              <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium bg-indigo-500/15 text-indigo-300 border border-indigo-500/30">
                <ShieldCheck className="h-3.5 w-3.5" />
                {modeLabel}
              </span>
              <span className="text-xs font-mono text-slate-400 bg-slate-800/80 px-2 py-0.5 rounded border border-slate-700">
                {skuCount} SKUs Loaded
              </span>
            </div>
            <p className="text-xs text-slate-400 mt-0.5">
              LangGraph Multi-Agent Supply Chain &amp; Procurement Optimizer &bull; ₹5,00,000 Cap &bull; HITL &gt; ₹1,00,000
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv,.json"
            onChange={handleFileChange}
            className="hidden"
          />

          <a
            href={templateUrl}
            download="industrial_skus_template.csv"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition"
          >
            <Download className="h-3.5 w-3.5" />
            CSV Template
          </a>

          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={isRunning}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition disabled:opacity-50"
          >
            <Upload className="h-3.5 w-3.5" />
            Upload CSV/JSON
          </button>

          <button
            type="button"
            onClick={onResetDefault}
            disabled={isRunning}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 transition disabled:opacity-50"
            title="Restore pre-loaded 12 industrial SKUs"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset 12 SKUs
          </button>

          <button
            type="button"
            onClick={onRunOptimizer}
            disabled={isRunning}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold bg-indigo-600 hover:bg-indigo-500 text-white shadow-lg shadow-indigo-600/25 transition disabled:opacity-60"
          >
            {isRunning ? (
              <>
                <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                Running Agents...
              </>
            ) : (
              <>
                <Play className="h-3.5 w-3.5 fill-current" />
                Run 3-Agent Optimizer
              </>
            )}
          </button>
        </div>
      </div>
    </header>
  );
}
