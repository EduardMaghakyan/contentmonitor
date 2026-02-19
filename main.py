import uvicorn

if __name__ == "__main__":
    uvicorn.run("content_moderator.app:app", host="0.0.0.0", port=8000, reload=True)
