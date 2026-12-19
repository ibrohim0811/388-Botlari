from fastapi import FastAPI
from api.auth import router


app = FastAPI()
app.include_router(router)

@app.get("/")
def start():
    return {"message":"Hello world"}