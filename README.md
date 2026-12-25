# AI Task Manager API
A FastAPI app with JWT login, SQLite storage and AI-generated subtasks (Groq).

## Features
- Register and log in (hashed passwords, JWT)
- Create, view, update and delete your own tasks
- Break a task into subtasks using AI

## Tech stack
Python, FastAPI, SQLite, Groq API, pytest, Docker

## Setup
Get a free API key from https://console.groq.com

Set the keys (Windows PowerShell):

```powershell
$env:SECRET_KEY = "any-long-random-string-of-at-least-32-characters"
$env:GROQ_API_KEY = "your-groq-key"
```

## Run with Docker
```powershell
docker build -t task-manager .
docker run --rm -p 8000:8000 -e SECRET_KEY -e GROQ_API_KEY task-manager
```

## Run without Docker
```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
fastapi dev main.py
```

## Try it
Open http://localhost:8000/docs, then:
1. Register with `/register`
2. Click **Authorize** and log in
3. Add a task with `POST /tasks`
4. Generate subtasks with `POST /tasks/{task_id}/subtasks`

## Run tests
```powershell
pip install pytest
python -m pytest -v
```