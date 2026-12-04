const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api';

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      ...(options.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const data = await response.json();
      detail = data.detail || detail;
    } catch {
      // ignore parse errors
    }
    throw new Error(detail);
  }

  return response.json();
}

export const api = {
  getHealth: () => request('/health'),
  getInventory: () => request('/inventory'),
  resetInventory: () => request('/inventory/reset'),
  uploadInventory: (file) => {
    const formData = new FormData();
    formData.append('file', file);
    return request('/inventory/upload', {
      method: 'POST',
      body: formData,
    });
  },
  startOptimizationRun: (payload = {}) =>
    request('/runs', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  listRuns: () => request('/runs'),
  getRun: (runId) => request(`/runs/${runId}`),
  submitHitlDecision: (runId, poNumber, decisionPayload) =>
    request(`/runs/${runId}/orders/${poNumber}/decision`, {
      method: 'POST',
      body: JSON.stringify(decisionPayload),
    }),
  reallocateDeferred: (runId) =>
    request(`/runs/${runId}/reallocate`, {
      method: 'POST',
    }),
  getTemplateDownloadUrl: () => `${API_BASE}/inventory/template.csv`,
};
