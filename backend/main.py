from fastapi import FastAPI
from database.db import engine, Base            
from routers.auth import router
from Models import tables   

app = FastAPI(
    title="Healthcare Clinical Assistant",
    version="1.0.0"
)

Base.metadata.create_all(bind=engine)

app.include_router(router)
