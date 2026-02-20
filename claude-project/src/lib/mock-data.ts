// Mock performance data
export interface PerformanceRecord {
  seq: number;
  model: string;
  prompt_tokens: number;
  cached_tokens: number;
  completion_tokens: number;
  ttft: number;
  tpot: number;
  tps: number;
  arrival_time: string;
  finish_time: string;
  e2e_latency: number;
}

export interface TestRecord {
  id: string;
  name: string;
  type: "capture" | "benchmark";
  created_at: string;
  target_address: string;
  model_name: string;
  dataset_source: string;
  total_requests: number;
  avg_ttft: number;
  avg_tps: number;
  avg_e2e_latency: number;
  status: "running" | "completed" | "stopped";
  storage_size: number;
}

function generatePerfData(count: number, baselineTtft: number, baselineTps: number): PerformanceRecord[] {
  return Array.from({ length: count }, (_, i) => {
    const promptTokens = Math.floor(Math.random() * 2000) + 200;
    const cachedTokens = Math.floor(promptTokens * Math.random() * 0.6);
    const completionTokens = Math.floor(Math.random() * 500) + 50;
    const ttft = baselineTtft + (Math.random() - 0.5) * baselineTtft * 0.4;
    const tps = baselineTps + (Math.random() - 0.5) * baselineTps * 0.3;
    const tpot = 1000 / tps;
    const decodeTime = tpot * completionTokens;
    return {
      seq: i + 1,
      model: "Qwen2.5-72B-Instruct",
      prompt_tokens: promptTokens,
      cached_tokens: cachedTokens,
      completion_tokens: completionTokens,
      ttft: Math.round(ttft * 100) / 100,
      tpot: Math.round(tpot * 100) / 100,
      tps: Math.round(tps * 100) / 100,
      arrival_time: new Date(Date.now() - (count - i) * 3000).toISOString(),
      finish_time: new Date(Date.now() - (count - i) * 3000 + ttft + decodeTime).toISOString(),
      e2e_latency: Math.round((ttft + decodeTime) * 100) / 100,
    };
  });
}

export const baselineData = generatePerfData(50, 320, 28);
export const optimizedData = generatePerfData(50, 85, 52);

export const testRecords: TestRecord[] = [
  {
    id: "rec-001",
    name: "基线采集_Qwen2.5-72B_生产环境",
    type: "capture",
    created_at: "2026-02-15T09:30:00Z",
    target_address: "10.0.1.100:8000",
    model_name: "Qwen2.5-72B-Instruct",
    dataset_source: "生产流量采集",
    total_requests: 500,
    avg_ttft: 318.5,
    avg_tps: 27.8,
    avg_e2e_latency: 2450.3,
    status: "completed",
    storage_size: 52428800,
  },
  {
    id: "rec-002",
    name: "优化后压测_Qwen2.5-72B_AICP加速",
    type: "benchmark",
    created_at: "2026-02-15T14:20:00Z",
    target_address: "10.0.1.101:10001",
    model_name: "Qwen2.5-72B-Instruct",
    dataset_source: "rec-001",
    total_requests: 500,
    avg_ttft: 86.2,
    avg_tps: 51.5,
    avg_e2e_latency: 980.7,
    status: "completed",
    storage_size: 48234500,
  },
  {
    id: "rec-003",
    name: "基线压测_60RPM",
    type: "benchmark",
    created_at: "2026-02-16T08:00:00Z",
    target_address: "10.0.1.100:8000",
    model_name: "Qwen2.5-72B-Instruct",
    dataset_source: "rec-001",
    total_requests: 300,
    avg_ttft: 345.1,
    avg_tps: 25.3,
    avg_e2e_latency: 2780.5,
    status: "completed",
    storage_size: 31457280,
  },
  {
    id: "rec-004",
    name: "实时采集中...",
    type: "capture",
    created_at: "2026-02-16T10:15:00Z",
    target_address: "10.0.1.100:8000",
    model_name: "Qwen2.5-72B-Instruct",
    dataset_source: "生产流量采集",
    total_requests: 127,
    avg_ttft: 305.8,
    avg_tps: 29.1,
    avg_e2e_latency: 2320.1,
    status: "running",
    storage_size: 13107200,
  },
];

// Deploy log lines for log viewer
export const DEPLOY_LOG_LINES: string[] = [
  "[2026-02-16 10:00:01] INFO  Starting deployment pipeline...",
  "[2026-02-16 10:00:02] INFO  Pulling image: registry.aicp.local/inference:v2.1.0",
  "[2026-02-16 10:00:15] INFO  Image pull complete (2.8 GB)",
  "[2026-02-16 10:00:16] INFO  Creating Pod aicp-inference-0 in namespace aicp-inference",
  "[2026-02-16 10:00:18] INFO  Pod scheduled on node gpu-node-01",
  "[2026-02-16 10:00:20] INFO  Container started, loading model weights...",
  "[2026-02-16 10:01:45] INFO  Model Qwen2.5-72B-Instruct loaded (4x NPU, 72B params)",
  "[2026-02-16 10:01:50] INFO  Initializing MindIE inference engine v1.0",
  "[2026-02-16 10:02:00] INFO  Warmup: running 10 prefill requests...",
  "[2026-02-16 10:02:12] INFO  Warmup complete. Avg TTFT: 82ms, Avg TPS: 53.2",
  "[2026-02-16 10:02:13] INFO  Health check passed: /health -> 200 OK",
  "[2026-02-16 10:02:14] INFO  Service ready at 10.0.1.101:10001",
];

// Dataset mock
export interface DatasetMock {
  id: string;
  name: string;
  source: "captured" | "uploaded";
  record_id?: string;
  total_samples: number;
  avg_input_tokens: number;
  avg_output_tokens: number;
  created_at: string;
  file_size: number;
}

export const DATASET_MOCKS: DatasetMock[] = [
  {
    id: "ds-001",
    name: "生产流量数据集_500条",
    source: "captured",
    record_id: "rec-001",
    total_samples: 500,
    avg_input_tokens: 1200,
    avg_output_tokens: 280,
    created_at: "2026-02-15T09:30:00Z",
    file_size: 12582912,
  },
  {
    id: "ds-002",
    name: "自定义测试集_200条",
    source: "uploaded",
    total_samples: 200,
    avg_input_tokens: 800,
    avg_output_tokens: 150,
    created_at: "2026-02-15T16:00:00Z",
    file_size: 5242880,
  },
];

// Compare task mock
export interface CompareTask {
  id: string;
  baseline_record_id: string;
  optimized_record_id: string;
  created_at: string;
  status: "pending" | "running" | "completed";
  result?: {
    ttft_improvement: number;
    tps_improvement: number;
    e2e_improvement: number;
  };
}

export const COMPARE_TASK_MOCK: CompareTask = {
  id: "cmp-001",
  baseline_record_id: "rec-001",
  optimized_record_id: "rec-002",
  created_at: "2026-02-15T15:00:00Z",
  status: "completed",
  result: {
    ttft_improvement: 72.9,
    tps_improvement: 85.3,
    e2e_improvement: 60.0,
  },
};

export function computeStats(data: PerformanceRecord[]) {
  const sortedTtft = [...data].sort((a, b) => a.ttft - b.ttft);
  const sortedE2e = [...data].sort((a, b) => a.e2e_latency - b.e2e_latency);
  const p = (arr: number[], pct: number) => arr[Math.floor(arr.length * pct / 100)] || 0;
  const ttftArr = sortedTtft.map(d => d.ttft);
  const e2eArr = sortedE2e.map(d => d.e2e_latency);
  const tpsArr = data.map(d => d.tps);
  const cacheHits = data.filter(d => d.cached_tokens > 0).length;

  return {
    avgTtft: Math.round(data.reduce((s, d) => s + d.ttft, 0) / data.length * 10) / 10,
    p50Ttft: Math.round(p(ttftArr, 50) * 10) / 10,
    p95Ttft: Math.round(p(ttftArr, 95) * 10) / 10,
    p99Ttft: Math.round(p(ttftArr, 99) * 10) / 10,
    avgTps: Math.round(data.reduce((s, d) => s + d.tps, 0) / data.length * 10) / 10,
    minTps: Math.round(Math.min(...tpsArr) * 10) / 10,
    maxTps: Math.round(Math.max(...tpsArr) * 10) / 10,
    avgE2e: Math.round(data.reduce((s, d) => s + d.e2e_latency, 0) / data.length * 10) / 10,
    p50E2e: Math.round(p(e2eArr, 50) * 10) / 10,
    p95E2e: Math.round(p(e2eArr, 95) * 10) / 10,
    p99E2e: Math.round(p(e2eArr, 99) * 10) / 10,
    cacheHitRate: Math.round(cacheHits / data.length * 1000) / 10,
    cacheHits,
    totalRequests: data.length,
  };
}
