# LLM Deploy & Optimize

LLM 推理服务性能测试与部署优化工具平台，提供从服务配置、性能基线采集、压力测试、优化对比到一键部署的全流程解决方案。

## 项目结构

```
.
├── claude-project/          # 主应用（前端 + 后端）
│   ├── src/                 # React 前端源码
│   └── backend/             # FastAPI 后端服务
├── llm-inference-forward/   # LLM 推理转发代理服务
├── model-deploy-optimize/   # 部署优化工具前端（独立版）
├── claude-edit/             # 需求文档与系统设计
└── test-llm-deploy/         # 部署环境配置文档
```

## 核心功能

- **服务配置** - 配置后端模型服务地址、tokenizer 路径、端口等参数
- **性能分析** - 被动流量捕获，自动采集推理性能指标（TTFT、TPOT、TPS 等）
- **压力测试** - 主动压测，支持自定义 RPM 或真实流量回放
- **测试记录** - 持久化存储测试结果，支持搜索、筛选、导出
- **性能对比** - 优化前后指标对比分析，可视化图表展示
- **报告导出** - 生成 PDF 格式的专业优化报告
- **一键部署** - 通过 Kubernetes API 部署优化后的推理模型

## 性能指标

| 指标 | 说明 |
|------|------|
| TTFT | Time To First Token，首 token 延迟 |
| TPOT | Time Per Output Token，单 token 生成耗时 |
| TPS | Tokens Per Second，吞吐量 |
| E2E Latency | 端到端请求处理延迟 |
| Cache Hit Rate | 前缀缓存命中率 |

## 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | React 18, TypeScript, Vite, TailwindCSS, shadcn/ui, Recharts |
| 后端 | Python, FastAPI, Uvicorn, SQLAlchemy |
| 转发服务 | FastAPI, aiohttp, FlaxKV, LiteLLM |
| 部署 | Docker, Kubernetes |
| 测试 | Vitest (前端), pytest (后端) |

## 快速开始

### 前端

```bash
cd claude-project
npm install
npm run dev
```

### 后端

```bash
cd claude-project/backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### LLM 转发服务

```bash
cd llm-inference-forward
pip install -e .
python -m openai_forward
```

详细部署说明参考 [llm-inference-forward/deploy.md](./llm-inference-forward/deploy.md)。

## 架构概览

```
客户端请求 → 前端 Web UI → FastAPI 后端
                              ↓
                        透明代理转发层
                              ↓
                    后端模型服务 (vLLM/SGLang/MindIE)
                              ↓
                        性能指标采集
                              ↓
                  数据存储 → 分析引擎 → 可视化展示 / PDF 报告
```

## 兼容的推理后端

- vLLM
- SGLang
- MindIE
- 其他 OpenAI 兼容 API 服务

## License

MIT
