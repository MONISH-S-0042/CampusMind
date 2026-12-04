from fastapi import Depends, FastAPI
from contextlib import asynccontextmanager
from psycopg_pool import ConnectionPool
from psycopg.rows import dict_row

from app.db.database import engine, get_db, db_url
from app.db.models import Base, User
from sqlalchemy.orm import Session
from app.services.authentication import auth
from starlette.middleware.sessions import SessionMiddleware
from app.services.chat import get_chat
from app.services.chat import message
from app.RAG.operations.data_ingestion import DataIngestion
from app.RAG.operations.vectore_store import get_vector_store
from app.RAG.operations.retrival_pipeline import get_retrival_pipeleine
from app.services import graph as graph_module

from langgraph.checkpoint.postgres import PostgresSaver
from fastapi.middleware.cors import CORSMiddleware

import os
from dotenv import load_dotenv

load_dotenv()

Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    with ConnectionPool(
        conninfo=db_url,
        min_size=0,
        max_size=5,
        max_idle=240,
        max_lifetime=1800,
        check=ConnectionPool.check_connection,
        kwargs={
            "autocommit": True,
            "prepare_threshold": 0,
            "row_factory": dict_row
        }
    ) as pool:

        with pool.connection() as conn:
            conn.execute("SELECT 1")

        checkpointer = PostgresSaver(pool)
        checkpointer.setup()

        graph_module.graph = graph_module.graph_builder.compile(
            checkpointer=checkpointer
        )

        yield

        graph_module.graph = None


app = FastAPI(lifespan=lifespan)

app.include_router(auth.router, prefix="/api/auth", tags=["jwt"])
app.include_router(get_chat.router, prefix="/api/chat", tags=["chat"])
app.include_router(message.router, prefix="/api/chat", tags=["message"])

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET")
)


@app.get("/")
def home():
    return {"message": "FastAPI working"}


@app.get("/chunks")
def chunks(db: Session = Depends(get_db), collection_name: str = "regulation_documents"):
    data_ingester = DataIngestion(db)
    data_ingester.ingest_data()

    store = get_vector_store()

    return {"count": store.client.get_collection(collection_name)}