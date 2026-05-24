from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="AI Rewards Concierge",
    description="Constraint-aware conversational loyalty rewards system",
    version="0.1.0"
)

# Allow frontend dev server during hackathon
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Route registration (add as each module is built) ──────────
from routes import profile, recommendations, redeem, chat

app.include_router(profile.router,         prefix="/profile",         tags=["Profile"])
app.include_router(recommendations.router, prefix="/recommendations", tags=["Recommendations"])
app.include_router(redeem.router,          prefix="/redeem",          tags=["Redeem"])
app.include_router(chat.router,            prefix="/chat",            tags=["Chat"])


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "AI Rewards Concierge"}