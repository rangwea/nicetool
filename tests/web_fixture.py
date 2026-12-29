import json


def bundle(server="app = FastAPI()", html="<html></html>"):
    return json.dumps(
        {"index.html": html, "server.py": "from fastapi import FastAPI\n" + server}
    )
