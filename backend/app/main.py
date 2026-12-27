from dotenv import load_dotenv
load_dotenv()
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .routers import jobs


@asynccontextmanager
async def lifespan(_app: FastAPI):
    jobs.mark_interrupted_candidates()
    yield


app = FastAPI(title="AI Hiring Manager Assistant", lifespan=lifespan)

# Allow frontend on localhost:3000
app.add_middleware(CORSMiddleware,allow_origins=["*"],allow_credentials=True,allow_methods=["*"],allow_headers=["*"],)
app.include_router(jobs.router, prefix="")
