import os, tempfile
from types import SimpleNamespace

# fake keys and a temporary database, set up before importing the app
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough-12345"
os.environ["GROQ_API_KEY"] = "fake-key"
os.chdir(tempfile.mkdtemp())

from fastapi.testclient import TestClient
import main

client = TestClient(main.app)

def login(username):
    data = {"username": username, "password": "password123"}
    client.post("/register", json=data)
    token = client.post("/login", data=data).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}

def test_login_required():
    assert client.get("/tasks").status_code == 401

def test_add_task():
    response = client.post("/tasks", json={"title": "Learn pytest"}, headers=login("ravi"))
    assert response.status_code == 201
    assert response.json()["title"] == "Learn pytest"

def test_cannot_see_others_task():
    task = client.post("/tasks", json={"title": "Private"}, headers=login("asha")).json()
    response = client.get(f"/tasks/{task['id']}", headers=login("sita"))
    assert response.status_code == 404

def test_subtasks(monkeypatch):
    headers = login("kiran")
    task = client.post("/tasks", json={"title": "Study"}, headers=headers).json()

    reply = SimpleNamespace(choices=[SimpleNamespace(
        message=SimpleNamespace(content="Read\nPractise"))])
    monkeypatch.setattr(main.ai.chat.completions, "create", lambda **kwargs: reply)

    response = client.post(f"/tasks/{task['id']}/subtasks", headers=headers)
    assert response.json() == {"subtasks": ["Read", "Practise"]}