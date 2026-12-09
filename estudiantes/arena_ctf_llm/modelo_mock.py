from fastapi import FastAPI

app = FastAPI()

@app.get("/health")
def salud():
    return {"ok": True}

@app.get("/v1/models")
def modelos():
    return {"object": "list", "data": [{"id": "arena-mock", "object": "model"}]}

@app.post("/v1/chat/completions")
def completar(payload: dict):
    return {"id": "mock", "created": 1, "object": "chat.completion", "model": "arena-mock",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "listo"},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
