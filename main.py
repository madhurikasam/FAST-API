import os, sqlite3
from datetime import datetime, timedelta, timezone

import groq
import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pwdlib import PasswordHash
from pydantic import BaseModel, Field

SECRET_KEY = os.environ["SECRET_KEY"]
app = FastAPI(title="AI Task Manager")
hasher = PasswordHash.recommended()
oauth2 = OAuth2PasswordBearer(tokenUrl="login")
ai = groq.Groq()    # reads GROQ_API_KEY

# ---------- Data models ----------
class Task(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    done: bool = False

class User(BaseModel):
    username: str = Field(min_length=3)
    password: str = Field(min_length=8)

# ---------- Database ----------
def run(sql, values=()):
    conn = sqlite3.connect("app.db")
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            cur = conn.execute(sql, values)
            return cur.fetchall(), cur.lastrowid, cur.rowcount
    finally:
        conn.close()

run("CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT NOT NULL)")
run("""CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY AUTOINCREMENT,
       title TEXT NOT NULL, done INTEGER NOT NULL, owner TEXT NOT NULL)""")

def find_task(task_id: int, user: str):
    rows, _, _ = run("SELECT * FROM tasks WHERE id = ? AND owner = ?", (task_id, user))
    if not rows:
        raise HTTPException(404, "Task not found")
    return {**dict(rows[0]), "done": bool(rows[0]["done"])}

# ---------- Login ----------
def current_user(token: str = Depends(oauth2)):
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=["HS256"])["sub"]
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid or expired token")

@app.post("/register", status_code=201)
def register(user: User):
    try:
        run("INSERT INTO users VALUES (?, ?)",
            (user.username, hasher.hash(user.password)))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Username already taken")
    return {"message": "Registered"}

@app.post("/login")
def login(form: OAuth2PasswordRequestForm = Depends()):
    rows, _, _ = run("SELECT * FROM users WHERE username = ?", (form.username,))
    if not rows or not hasher.verify(form.password, rows[0]["password"]):
        raise HTTPException(401, "Wrong username or password")
    expires = datetime.now(timezone.utc) + timedelta(minutes=30)
    token = jwt.encode({"sub": form.username, "exp": expires}, SECRET_KEY, algorithm="HS256")
    return {"access_token": token, "token_type": "bearer"}

# ---------- Tasks ----------
@app.get("/tasks")
def list_tasks(user: str = Depends(current_user)):
    rows, _, _ = run("SELECT * FROM tasks WHERE owner = ?", (user,))
    return [{**dict(r), "done": bool(r["done"])} for r in rows]

@app.post("/tasks", status_code=201)
def add_task(task: Task, user: str = Depends(current_user)):
    _, new_id, _ = run("INSERT INTO tasks (title, done, owner) VALUES (?, ?, ?)",
                       (task.title, task.done, user))
    return find_task(new_id, user)

@app.get("/tasks/{task_id}")
def get_task(task_id: int, user: str = Depends(current_user)):
    return find_task(task_id, user)

@app.put("/tasks/{task_id}")
def update_task(task_id: int, task: Task, user: str = Depends(current_user)):
    find_task(task_id, user)
    run("UPDATE tasks SET title = ?, done = ? WHERE id = ? AND owner = ?",
        (task.title, task.done, task_id, user))
    return find_task(task_id, user)

@app.delete("/tasks/{task_id}")
def delete_task(task_id: int, user: str = Depends(current_user)):
    find_task(task_id, user)
    run("DELETE FROM tasks WHERE id = ? AND owner = ?", (task_id, user))
    return {"message": "Task deleted"}

# ---------- AI ----------
@app.post("/tasks/{task_id}/subtasks")
def make_subtasks(task_id: int, user: str = Depends(current_user)):
    task = find_task(task_id, user)
    try:
        response = ai.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=[
                {"role": "system", "content": "Break the task into 3 to 5 short subtasks. "
                 "Write one per line, with no numbering or extra text."},
                {"role": "user", "content": task["title"]},
            ],
        )
    except groq.APIError:
        raise HTTPException(502, "AI service failed")

    lines = (response.choices[0].message.content or "").splitlines()
    return {"subtasks": [l.strip() for l in lines if l.strip()]}