import json, os, sqlite3, secrets
from datetime import date, datetime
from functools import wraps
from flask import Flask, jsonify, request, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
from agents.travel_manager import plan
from services.llm_service import LLMServiceError

load_dotenv()
app = Flask(__name__, static_folder="frontend", static_url_path="")
DB = os.path.join(os.path.dirname(__file__), "travel_planner.db")

def db():
    con = sqlite3.connect(DB); con.row_factory = sqlite3.Row; return con

def init_db():
    con = db()
    con.executescript('''CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, password_hash TEXT, token TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS trips (id INTEGER PRIMARY KEY, user_id INTEGER, destination TEXT, start_date TEXT, end_date TEXT, budget REAL, total REAL, plan TEXT, created_at TEXT);''')
    con.close()

def auth(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        token = request.headers.get("Authorization", "").replace("Bearer ", "")
        con = db(); user = con.execute("SELECT * FROM users WHERE token=?", (token,)).fetchone(); con.close()
        if not user: return jsonify(error="Please log in to continue."), 401
        return fn(user, *args, **kwargs)
    return wrapped

def payload_error(data):
    needed = ["source", "destination", "start_date", "end_date", "travelers", "budget", "interests", "travel_style"]
    if any(not data.get(x) for x in needed): return "Please complete every trip detail."
    if int(data["travelers"]) < 1 or float(data["budget"]) <= 0: return "Travelers and budget must be greater than zero."
    try:
        start_date = date.fromisoformat(data["start_date"])
        end_date = date.fromisoformat(data["end_date"])
    except (TypeError, ValueError):
        return "Enter valid departure and return dates."
    if start_date < date.today(): return "Your departure date cannot be in the past."
    if end_date <= start_date: return "Your return date must be after your departure date."

@app.post("/api/auth/register")
def register():
    d = request.get_json() or {}
    if not d.get("name") or not d.get("email") or len(d.get("password", "")) < 6: return jsonify(error="Enter your name, a valid email and a password of at least 6 characters."), 400
    try:
        con = db(); con.execute("INSERT INTO users(name,email,password_hash,created_at) VALUES(?,?,?,?)", (d["name"], d["email"].lower(), generate_password_hash(d["password"]), datetime.now().isoformat())); con.commit(); con.close()
        return jsonify(message="Account created. You can now sign in."), 201
    except sqlite3.IntegrityError: return jsonify(error="An account with that email already exists."), 409

@app.post("/api/auth/login")
def login():
    d = request.get_json() or {}; con = db(); user = con.execute("SELECT * FROM users WHERE email=?", (d.get("email", "").lower(),)).fetchone()
    if not user or not check_password_hash(user["password_hash"], d.get("password", "")): con.close(); return jsonify(error="That email or password is not correct."), 401
    token = secrets.token_urlsafe(32); con.execute("UPDATE users SET token=? WHERE id=?", (token, user["id"])); con.commit(); con.close(); return jsonify(token=token, name=user["name"])

@app.post("/api/trips/plan")
@auth
def trip_plan(user):
    data = request.get_json() or {}; err = payload_error(data)
    if err: return jsonify(error=err), 400
    data["travelers"] = int(data["travelers"]); data["budget"] = float(data["budget"])
    data["days"] = (date.fromisoformat(data["end_date"]) - date.fromisoformat(data["start_date"])).days
    try: result = plan(data)
    except (LLMServiceError, ValueError, KeyError, TypeError) as exc:
        app.logger.warning("Trip planning failed: %s", exc.__cause__ or exc)
        return jsonify(error=f"Unable to generate your itinerary: {exc}"), 503
    con = db(); cur = con.execute("INSERT INTO trips(user_id,destination,start_date,end_date,budget,total,plan,created_at) VALUES(?,?,?,?,?,?,?,?)", (user["id"], data["destination"], data["start_date"], data["end_date"], data["budget"], result["budget"]["total_cost"], json.dumps(result), datetime.now().isoformat())); con.commit(); con.close(); result["id"] = cur.lastrowid
    return jsonify(result)

@app.get("/api/trips")
@auth
def trips(user):
    con = db(); rows = con.execute("SELECT id,destination,start_date,end_date,budget,total,created_at FROM trips WHERE user_id=? ORDER BY id DESC", (user["id"],)).fetchall(); con.close(); return jsonify([dict(r) for r in rows])

@app.get("/api/trips/<int:trip_id>")
@auth
def trip(user, trip_id):
    con = db(); row = con.execute("SELECT plan FROM trips WHERE id=? AND user_id=?", (trip_id,user["id"])).fetchone(); con.close()
    return (jsonify(json.loads(row["plan"])), 200) if row else (jsonify(error="Trip not found."), 404)

@app.delete("/api/trips/<int:trip_id>")
@auth
def delete_trip(user, trip_id):
    con=db(); con.execute("DELETE FROM trips WHERE id=? AND user_id=?", (trip_id,user["id"])); con.commit(); con.close(); return jsonify(message="Trip removed.")

@app.get("/")
def root(): return send_from_directory("frontend", "index.html")

if __name__ == "__main__": init_db(); app.run(debug=os.getenv("FLASK_DEBUG") == "1")
