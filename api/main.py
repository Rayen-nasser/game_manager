from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.db.mongo import close_mongo

app = FastAPI(
    title="Game Data Manager",
    description="Multiplayer game data management — MongoDB · PostgreSQL · JSON logs",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi import Request

from api.routes import players, scores, relations, logs
app.include_router(players.router,   prefix="/players",   tags=["Players"])
app.include_router(scores.router,    prefix="/scores",    tags=["Scores"])
app.include_router(relations.router, prefix="/relations", tags=["Relations"])
app.include_router(logs.router,      prefix="/logs",      tags=["Logs"])

# Mount static files
app.mount("/static", StaticFiles(directory="frontend/static"), name="static")
templates = Jinja2Templates(directory="frontend/templates")

@app.get("/")
def dashboard(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/health", tags=["Health"])
def health():
    return {"status": "healthy"}


@app.on_event("shutdown")
def shutdown():
    close_mongo()
