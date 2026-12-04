import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  BarChart3,
  ClipboardList,
  Handshake,
  Terminal,
} from 'lucide-react';
import { api } from './api/client';
import { HeaderBar } from './components/HeaderBar';
import { AgentPipelineBar } from './components/AgentPipelineBar';
import { KpiStrip } from './components/KpiStrip';
import { HitlQueuePanel } from './components/HitlQueuePanel';
import { PurchaseOrdersTable } from './components/PurchaseOrdersTable';
import { InventoryRiskTable } from './components/InventoryRiskTable';
import { SupplierMatrixPanel } from './components/SupplierMatrixPanel';
import { AgentTracePanel } from './components/AgentTracePanel';

const TABS = [
  { id: 'overview', label: 'Procurement & HITL Queue', icon: ClipboardList },
  { id: 'inventory', label: 'Inventory & Risk Matrix', icon: BarChart3 },
  { id: 'suppliers', label: 'Supplier Trade-Offs', icon: Handshake },
  { id: 'trace', label: 'Agent Trace Log', icon: Terminal },
];

export default function App() {
  const [health, setHealth] = useState(null);
  const [inventory, setInventory] = useState([]);
  const [runState, setRunState] = useState(null);
  const [activeTab, setActiveTab] = useState('overview');
  const [isRunning, setIsRunning] = useState(false);
  const [busyPoNumber, setBusyPoNumber] = useState(null);
  const [banner, setBanner] = useState(null);

  const showBanner = useCallback((type, message) => {
    setBanner({ type, message });
  }, []);

  const handleRunOptimizer = useCallback(async () => {
    setIsRunning(true);
    setBanner(null);
    try {
      const result = await api.startOptimizationRun();
      setRunState(result);
      setActiveTab('overview');
    } catch (err) {
      showBanner('error', err.message || 'Failed to execute optimization run.');
    } finally {
      setIsRunning(false);
    }
  }, [showBanner]);

  useEffect(() => {
    let mounted = true;
    async function bootstrap() {
      try {
        const [healthData, invData, existingRuns] = await Promise.all([
          api.getHealth(),
          api.getInventory(),
          api.listRuns(),
        ]);
        if (!mounted) return;
        setHealth(healthData);
        setInventory(invData);

        if (existingRuns.length > 0) {
          setRunState(existingRuns[0]);
        } else {
          setIsRunning(true);
          const initialRun = await api.startOptimizationRun();
          if (mounted) {
            setRunState(initialRun);
          }
        }
      } catch (err) {
        if (mounted) {
          showBanner(
            'error',
            `Backend connection error: ${err.message}. Ensure FastAPI is running on port 8000.`,
          );
        }
      } finally {
        if (mounted) setIsRunning(false);
      }
    }
    bootstrap();
    return () => {
      mounted = false;
    };
  }, [showBanner]);

  const handleUploadFile = async (file) => {
    setIsRunning(true);
    setBanner(null);
    try {
      const uploadedSkus = await api.uploadInventory(file);
      setInventory(uploadedSkus);
      const result = await api.startOptimizationRun();
      setRunState(result);
      showBanner('success', `Uploaded ${uploadedSkus.length} SKUs from ${file.name} and ran 3-agent optimizer.`);
    } catch (err) {
      showBanner('error', err.message || 'Upload failed.');
    } finally {
      setIsRunning(false);
    }
  };

  const handleResetDefault = async () => {
    setIsRunning(true);
    setBanner(null);
    try {
      const defaultSkus = await api.resetInventory();
      setInventory(defaultSkus);
      const result = await api.startOptimizationRun();
      setRunState(result);
      showBanner('success', 'Restored pre-loaded 12 industrial SKUs and re-ran optimization.');
    } catch (err) {
      showBanner('error', err.message || 'Reset failed.');
    } finally {
      setIsRunning(false);
    }
  };

  const handleSubmitDecision = async (poNumber, decisionPayload) => {
    if (!runState) return;
    setBusyPoNumber(poNumber);
    setBanner(null);
    try {
      const updated = await api.submitHitlDecision(runState.run_id, poNumber, decisionPayload);
      setRunState(updated);
      showBanner(
        'success',
        `${poNumber} marked as ${decisionPayload.decision === 'APPROVE' ? 'APPROVED' : 'REJECTED'}.`,
      );
    } catch (err) {
      showBanner('error', err.message || 'Failed to record HITL decision.');
    } finally {
      setBusyPoNumber(null);
    }
  };

  const handleReallocateDeferred = async () => {
    if (!runState) return;
    setBusyPoNumber('REALLOCATE');
    setBanner(null);
    try {
      const updated = await api.reallocateDeferred(runState.run_id);
      setRunState(updated);
      showBanner('success', 'Re-evaluated deferred orders against remaining ₹5,00,000 budget.');
    } catch (err) {
      showBanner('error', err.message || 'Failed to re-allocate deferred orders.');
    } finally {
      setBusyPoNumber(null);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <HeaderBar
        health={health}
        isRunning={isRunning}
        skuCount={inventory.length}
        onRunOptimizer={handleRunOptimizer}
        onUploadFile={handleUploadFile}
        onResetDefault={handleResetDefault}
        templateUrl={api.getTemplateDownloadUrl()}
      />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
        {banner && (
          <div
            className={`rounded-xl border px-4 py-3 text-xs flex items-center justify-between gap-3 ${
              banner.type === 'error'
                ? 'bg-rose-500/10 border-rose-500/40 text-rose-200'
                : 'bg-emerald-500/10 border-emerald-500/40 text-emerald-200'
            }`}
          >
            <div className="flex items-center gap-2">
              <Activity className="h-4 w-4 shrink-0" />
              <span>{banner.message}</span>
            </div>
            <button
              type="button"
              onClick={() => setBanner(null)}
              className="text-slate-400 hover:text-white text-xs font-semibold"
            >
              Dismiss
            </button>
          </div>
        )}

        <AgentPipelineBar runState={runState} onSelectTab={setActiveTab} />

        <KpiStrip runState={runState} activeInventoryCount={inventory.length} />

        {/* Navigation Tabs */}
        <div className="border-b border-slate-800 flex items-center gap-1 overflow-x-auto">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            const pendingCount =
              tab.id === 'overview'
                ? runState?.purchase_orders?.filter((p) => p.status === 'PENDING_HITL_APPROVAL').length || 0
                : 0;

            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex items-center gap-2 px-4 py-2.5 text-xs font-semibold border-b-2 transition whitespace-nowrap ${
                  active
                    ? 'border-indigo-500 text-white'
                    : 'border-transparent text-slate-400 hover:text-slate-200'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {tab.label}
                {pendingCount > 0 && (
                  <span className="px-1.5 py-0.2 rounded-full text-[10px] bg-amber-500/20 text-amber-200 border border-amber-400/40">
                    {pendingCount}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        {/* Tab Content */}
        {activeTab === 'overview' && (
          <div className="space-y-6">
            <HitlQueuePanel
              runState={runState}
              onSubmitDecision={handleSubmitDecision}
              onReallocateDeferred={handleReallocateDeferred}
              busyPoNumber={busyPoNumber}
            />
            <PurchaseOrdersTable purchaseOrders={runState?.purchase_orders || []} />
          </div>
        )}

        {activeTab === 'inventory' && (
          <InventoryRiskTable
            skus={inventory}
            analyses={runState?.inventory_analyses || []}
          />
        )}

        {activeTab === 'suppliers' && (
          <SupplierMatrixPanel selections={runState?.supplier_selections || []} />
        )}

        {activeTab === 'trace' && (
          <AgentTracePanel
            logs={runState?.agent_logs || []}
            runId={runState?.run_id}
            modeUsed={runState?.mode_used}
          />
        )}
      </main>
    </div>
  );
}
