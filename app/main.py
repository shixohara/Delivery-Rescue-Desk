from fastapi import FastAPI

app = FastAPI(title="Delivery Rescue Desk")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
