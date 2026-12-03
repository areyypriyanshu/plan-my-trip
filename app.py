import json, os, sqlite3
from datetime import date, datetime
from functools import wraps
from flask import Flask, jsonify, redirect, request, send_from_directory
from dotenv import load_dotenv
from agents.travel_manager import plan
from services.clerk_auth import ClerkAuthError, clerk_settings, verify_token
from services.clerk_users import ClerkProfileError, fetch_profile
from services.llm_service import LLMServiceError

load_dotenv()
app = Flask(__name__, static_folder="frontend", static_url_path="")
DB = os.getenv("DATABASE_PATH") or os.path.join(os.path.dirname(__file__), "travel_planner.db")

def db():
    con = sqlite3.connect(DB); con.row_factory = sqlite3.Row; return con

def init_db():
    con = db()
    con.executescript('''CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, clerk_user_id TEXT, email TEXT, name TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS trips (id INTEGER PRIMARY KEY, user_id INTEGER, destination TEXT, start_date TEXT, end_date TEXT, budget REAL, total REAL, plan TEXT, created_at TEXT);''')
    # A database made before Clerk still has the old password columns. Only
    # the column below is needed now, so it is added in place and the old
    # rows are left untouched.
    if "clerk_user_id" not in {row["name"] for row in con.execute("PRAGMA table_info(users)")}:
        con.execute("ALTER TABLE users ADD COLUMN clerk_user_id TEXT")
    con.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_clerk_user_id ON users(clerk_user_id)")
    con.commit(); con.close()

init_db()

def bearer_token():
    header = request.headers.get("Authorization", "")
    return header[7:].strip() if header[:7].lower() == "bearer " else ""

def user_for(clerk_user_id):
    """The local row for a Clerk user, made the first time that user is seen."""
    con = db(); row = con.execute("SELECT * FROM users WHERE clerk_user_id=?", (clerk_user_id,)).fetchone(); con.close()
    if row: return row
    profile = fetch_profile(clerk_user_id)
    con = db()
    try:
        con.execute("INSERT INTO users(clerk_user_id,email,name,created_at) VALUES(?,?,?,?)", (clerk_user_id, profile["email"], profile["name"], datetime.now().isoformat())); con.commit()
    except sqlite3.IntegrityError:
        pass  # a parallel request created it first
    row = con.execute("SELECT * FROM users WHERE clerk_user_id=?", (clerk_user_id,)).fetchone(); con.close(); return row

def auth(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        token = bearer_token()
        if not token: return jsonify(error="Please sign in to continue."), 401
        try: claims = verify_token(token)
        except ClerkAuthError as exc: return jsonify(error=str(exc)), 401
        try: user = user_for(claims["sub"])
        except ClerkProfileError as exc:
            app.logger.warning("Could not read the Clerk profile: %s", exc)
            return jsonify(error="We could not open your account. Please try again."), 502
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

@app.get("/api/config")
def public_config():
    try: settings = clerk_settings()
    except ClerkAuthError as exc: return jsonify(error=str(exc)), 500
    return jsonify(clerk_publishable_key=settings.publishable_key, clerk_frontend_api=settings.frontend_api_host)

@app.get("/api/auth/me")
@auth
def me(user):
    return jsonify(name=user["name"], email=user["email"])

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

@app.get("/sign-in")
def sign_in(): return redirect("/login.html")

@app.get("/sign-up")
def sign_up(): return redirect("/register.html")

@app.get("/")
def root(): return send_from_directory("frontend", "index.html")

if __name__ == "__main__": app.run(debug=os.getenv("FLASK_DEBUG") == "1")
