from fastapi import FastAPI, Query
from typing import Optional

app = FastAPI(
    title="ROUTIQ Backend API",
    description="Lane 3 Backend - Review II skeleton",
    version="0.1.0",
)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "routiq-backend"
    }


@app.post("/route")
def route():
    return {
        "fastest_route": {
            "path": [],
            "distance_m": 0,
            "duration_s": 0
        },
        "safety_route": {
            "path": [],
            "distance_m": 0,
            "duration_s": 0
        },
        "flagged_segments": []
    }


@app.get("/risk-layer")
def risk_layer(
    bbox: Optional[str] = Query(None),
    time_bucket: str = "day"
):
    return {
        "bbox": bbox,
        "time_bucket": time_bucket,
        "localities": []
    }


@app.get("/api/pois")
def get_pois(
    bbox: Optional[str] = Query(None),
    type: Optional[str] = Query(None)
):
    return []


@app.get("/api/pois/search")
def search_pois(q: str = Query(..., min_length=1)):
    return []


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "backend.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True
    )