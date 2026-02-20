"""FastAPI application — REST API for AICP Toolkit."""

from __future__ import annotations

from typing import List

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.benchmark import BenchmarkRunner, get_benchmark_runner
from app.capture import CaptureManager, get_capture_manager
from app.compare import compare_records
from app.database import get_db, init_db
from app.deployer import K8sDeployer
from app.models import DeployConfig, DeployResult, DeployStatus, LogsResponse
from app.proxy import ProxyManager, get_proxy_manager
from app.records import (
    delete_record,
    export_record,
    get_record,
    get_samples,
    list_records,
    update_record,
)
from app.schemas import (
    BenchmarkStartRequest,
    BenchmarkStatus,
    CaptureStartRequest,
    CaptureStatus,
    CompareRequest,
    CompareResult,
    ProxyConfig,
    ProxyStatus,
    RecordListResponse,
    RecordOut,
    RecordUpdate,
    SampleOut,
)

app = FastAPI(title="AICP Toolkit API", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    init_db()


# ===================================================================
# Deploy endpoints (K8s)
# ===================================================================

_deployer: K8sDeployer | None = None


def get_deployer() -> K8sDeployer:
    global _deployer
    if _deployer is None:
        _deployer = K8sDeployer()
    return _deployer


@app.post("/api/deploy", response_model=DeployResult)
def create_deployment(
    config: DeployConfig,
    deployer: K8sDeployer = Depends(get_deployer),
):
    try:
        return deployer.create_resources(config)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/deploy/{name}/status", response_model=DeployStatus)
def deployment_status(
    name: str,
    namespace: str = Query("default"),
    deployer: K8sDeployer = Depends(get_deployer),
):
    return deployer.get_status(namespace, name)


@app.delete("/api/deploy/{name}")
def delete_deployment(
    name: str,
    namespace: str = Query("default"),
    deployer: K8sDeployer = Depends(get_deployer),
):
    deployer.delete_resources(namespace, name)
    return {"status": "deleted", "name": name}


@app.post("/api/deploy/{name}/restart")
def restart_deployment(
    name: str,
    namespace: str = Query("default"),
    deployer: K8sDeployer = Depends(get_deployer),
):
    try:
        deployer.restart(namespace, name)
        return {"status": "restarting", "name": name}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/deploy/{name}/logs", response_model=LogsResponse)
def deployment_logs(
    name: str,
    namespace: str = Query("default"),
    tail: int = Query(200, ge=1, le=5000),
    deployer: K8sDeployer = Depends(get_deployer),
):
    logs = deployer.get_logs(namespace, name, tail=tail)
    return LogsResponse(logs=logs)


# ===================================================================
# Records endpoints
# ===================================================================

@app.get("/api/records", response_model=RecordListResponse)
def api_list_records(
    search: str = Query(""),
    type: str = Query(""),
    status: str = Query(""),
    sort_by: str = Query("created_at"),
    sort_order: str = Query("desc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return list_records(
        db,
        search=search,
        type_filter=type,
        status_filter=status,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@app.get("/api/records/{record_id}", response_model=RecordOut)
def api_get_record(record_id: str, db: Session = Depends(get_db)):
    rec = get_record(db, record_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Record not found")
    return RecordOut.model_validate(rec)


@app.put("/api/records/{record_id}", response_model=RecordOut)
def api_update_record(record_id: str, body: RecordUpdate, db: Session = Depends(get_db)):
    if body.name is None:
        raise HTTPException(status_code=400, detail="name is required")
    rec = update_record(db, record_id, body.name)
    if rec is None:
        raise HTTPException(status_code=404, detail="Record not found")
    return RecordOut.model_validate(rec)


@app.delete("/api/records/{record_id}")
def api_delete_record(record_id: str, db: Session = Depends(get_db)):
    ok = delete_record(db, record_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Record not found")
    return {"status": "deleted", "id": record_id}


@app.get("/api/records/{record_id}/samples", response_model=List[SampleOut])
def api_get_samples(record_id: str, db: Session = Depends(get_db)):
    rec = get_record(db, record_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Record not found")
    return get_samples(db, record_id)


@app.get("/api/records/{record_id}/export")
def api_export_record(
    record_id: str,
    format: str = Query("json", pattern="^(json|csv)$"),
    db: Session = Depends(get_db),
):
    content = export_record(db, record_id, fmt=format)
    if content is None:
        raise HTTPException(status_code=404, detail="Record not found")
    media = "application/json" if format == "json" else "text/csv"
    return Response(content=content, media_type=media)


# ===================================================================
# Proxy config endpoints
# ===================================================================

@app.get("/api/proxy/status", response_model=ProxyStatus)
def api_proxy_status(mgr: ProxyManager = Depends(get_proxy_manager)):
    return mgr.status()


@app.get("/api/proxy/config", response_model=ProxyConfig)
def api_proxy_get_config(mgr: ProxyManager = Depends(get_proxy_manager)):
    return mgr.config


@app.put("/api/proxy/config", response_model=ProxyConfig)
def api_proxy_update_config(cfg: ProxyConfig, mgr: ProxyManager = Depends(get_proxy_manager)):
    return mgr.update_config(cfg)


@app.post("/api/proxy/start", response_model=ProxyStatus)
def api_proxy_start(mgr: ProxyManager = Depends(get_proxy_manager)):
    return mgr.start()


@app.post("/api/proxy/stop", response_model=ProxyStatus)
def api_proxy_stop(mgr: ProxyManager = Depends(get_proxy_manager)):
    return mgr.stop()


@app.post("/api/proxy/test-connection")
def api_proxy_test_connection(mgr: ProxyManager = Depends(get_proxy_manager)):
    return mgr.test_connection()


# ===================================================================
# Capture (Performance Analysis) endpoints
# ===================================================================

@app.post("/api/capture/start", response_model=CaptureStatus)
def api_capture_start(
    req: CaptureStartRequest,
    mgr: CaptureManager = Depends(get_capture_manager),
):
    return mgr.start(req)


@app.post("/api/capture/stop", response_model=CaptureStatus)
def api_capture_stop(mgr: CaptureManager = Depends(get_capture_manager)):
    return mgr.stop()


@app.get("/api/capture/status", response_model=CaptureStatus)
def api_capture_status(mgr: CaptureManager = Depends(get_capture_manager)):
    return mgr.status()


# ===================================================================
# Benchmark endpoints
# ===================================================================

@app.post("/api/benchmark/start", response_model=BenchmarkStatus)
def api_benchmark_start(
    req: BenchmarkStartRequest,
    runner: BenchmarkRunner = Depends(get_benchmark_runner),
):
    return runner.start(req)


@app.post("/api/benchmark/stop", response_model=BenchmarkStatus)
def api_benchmark_stop(runner: BenchmarkRunner = Depends(get_benchmark_runner)):
    return runner.stop()


@app.get("/api/benchmark/status", response_model=BenchmarkStatus)
def api_benchmark_status(runner: BenchmarkRunner = Depends(get_benchmark_runner)):
    return runner.status()


# ===================================================================
# Comparison endpoints
# ===================================================================

@app.post("/api/compare", response_model=CompareResult)
def api_compare(req: CompareRequest, db: Session = Depends(get_db)):
    result = compare_records(db, req)
    if result is None:
        raise HTTPException(status_code=404, detail="One or both records not found")
    return result


@app.post("/api/compare/export-pdf")
def api_compare_export_pdf(req: CompareRequest, db: Session = Depends(get_db)):
    result = compare_records(db, req)
    if result is None:
        raise HTTPException(status_code=404, detail="One or both records not found")

    from app.pdf_report import generate_compare_pdf
    from app.records import get_samples

    baseline_samples = [
        {"ttft": s.ttft, "tps": s.tps, "e2e_latency": s.e2e_latency}
        for s in get_samples(db, req.baseline_record_id)
    ]
    optimized_samples = [
        {"ttft": s.ttft, "tps": s.tps, "e2e_latency": s.e2e_latency}
        for s in get_samples(db, req.optimized_record_id)
    ]

    pdf_bytes = generate_compare_pdf(result, baseline_samples, optimized_samples)

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="compare_{req.baseline_record_id}_vs_{req.optimized_record_id}.pdf"'
        },
    )


# ===================================================================
# Health
# ===================================================================

@app.get("/health")
def health():
    return {"status": "ok"}
