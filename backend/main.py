
from fastapi import FastAPI

app = FastAPI(
    title="Solana Sentinel API",
    description="Autonomous blockchain threat intelligence platform",
    version="0.1.0"
)

@app.get("/")
def root():
    return {
        "project": "Solana Sentinel",
        "status": "operational",
        "message": "Threat intelligence engine is running."
    }

@app.get("/health")
def health():
    return {"status": "healthy"}
