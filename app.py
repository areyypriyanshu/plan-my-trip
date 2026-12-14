import json, math, os, sqlite3, time
from datetime import date, datetime, timedelta, timezone
from functools import wraps
from flask import Flask, jsonify, redirect, request, send_from_directory
from flask_cors import CORS
from dotenv import load_dotenv
from agents.travel_manager import plan
from services.clerk_auth import ClerkAuthError, clerk_settings, verify_token
from services.clerk_users import ClerkProfileError, fetch_profile
from services.llm_service import LLMServiceError

load_dotenv()
app = Flask(__name__, static_folder="frontend", static_url_path="")
# A trip brief is a few hundred bytes; anything far larger is abuse, and
# capping it keeps a single request from spending huge model input tokens.
app.config["MAX_CONTENT_LENGTH"] = 16_384

@app.after_request
def security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response

# The frontend may be served from another origin (Cloudflare Pages) while this
# API runs on Render. Bearer tokens are used, never cookies, so no credentialed
# CORS is needed; only the listed origins may read API responses.
_cors_origins = [o.strip().rstrip("/") for o in (
    os.getenv("CORS_ALLOWED_ORIGINS")
    or os.getenv("CLERK_ALLOWED_ORIGINS")
    or "https://planmytrip.dpdns.org,http://localhost:5000"
).split(",") if o.strip()]
CORS(app, resources={r"/api/*": {"origins": _cors_origins}}, max_age=86400)

def _env_limit(name, default):
    try: return max(0, int(os.getenv(name, default)))
    except ValueError: return default

# Parsed once at startup so a typo in the dashboard cannot 500 every plan.
DAILY_PLAN_LIMIT = _env_limit("DAILY_PLAN_LIMIT", 5)
GLOBAL_DAILY_PLAN_LIMIT = _env_limit("GLOBAL_DAILY_PLAN_LIMIT", 0)
IST = timezone(timedelta(hours=5, minutes=30))
DB = os.getenv("DATABASE_PATH") or os.path.join(os.path.dirname(__file__), "travel_planner.db")

def db():
    con = sqlite3.connect(DB); con.row_factory = sqlite3.Row
    con.execute("PRAGMA busy_timeout=5000")
    return con

def init_db():
    con = db()
    con.executescript('''CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, clerk_user_id TEXT, email TEXT, name TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS trips (id INTEGER PRIMARY KEY, user_id INTEGER, destination TEXT, start_date TEXT, end_date TEXT, budget REAL, total REAL, plan TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS plan_attempts (id INTEGER PRIMARY KEY, user_id INTEGER, created_at TEXT);''')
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

# Clerk profile retries are backed off per user so a broken secret key
# cannot add latency or log spam to every authenticated request.
_profile_retry_at = {}

def user_for(clerk_user_id):
    """The local row for a Clerk user, made the first time that user is seen.

    The session token has already been verified by the time this runs, so the
    profile read only supplies a name and email for greeting. If Clerk's
    Backend API refuses or is unreachable, the account still opens with a
    placeholder and the profile is retried on a later request while the
    email is still empty, instead of blocking trip planning on it.
    """
    con = db(); row = con.execute("SELECT * FROM users WHERE clerk_user_id=?", (clerk_user_id,)).fetchone(); con.close()
    if row and row["email"]: return row
    if row and time.monotonic() < _profile_retry_at.get(clerk_user_id, 0): return row
    try:
        profile = fetch_profile(clerk_user_id)
        if not profile["email"]:
            _profile_retry_at[clerk_user_id] = time.monotonic() + 300
    except ClerkProfileError as exc:
        app.logger.warning("Could not read the Clerk profile: %s", exc)
        _profile_retry_at[clerk_user_id] = time.monotonic() + 300
        if row: return row
        profile = {"email": "", "name": "Traveler"}
    con = db()
    if row:
        con.execute("UPDATE users SET email=?, name=? WHERE clerk_user_id=? AND (email='' OR email IS NULL)", (profile["email"], profile["name"], clerk_user_id)); con.commit()
    else:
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

TRAVEL_STYLES = {"Budget", "Balanced", "Luxury"}
INTERESTS = {"Nature", "Adventure", "Beaches", "Historical", "Food", "Shopping", "Culture"}

def payload_error(data):
    if not isinstance(data, dict): return "Please complete every trip detail."
    needed = ["source", "destination", "start_date", "end_date", "travelers", "budget", "interests", "travel_style"]
    if any(not data.get(x) for x in needed): return "Please complete every trip detail."
    for field in ("source", "destination"):
        if not isinstance(data[field], str) or len(data[field].strip()) > 100:
            return "Please keep place names under 100 characters."
    try:
        travelers = int(data["travelers"]); budget = float(data["budget"])
    except (TypeError, ValueError):
        return "Travelers and budget must be numbers."
    if not math.isfinite(budget) or travelers < 1 or travelers > 50 or budget <= 0 or budget > 10_000_000:
        return "Travelers and budget must be sensible numbers."
    if data["travel_style"] not in TRAVEL_STYLES: return "Choose a travel style."
    if (not isinstance(data["interests"], list) or len(data["interests"]) > len(INTERESTS)
            or any(i not in INTERESTS for i in data["interests"])):
        return "Choose interests from the list."
    try:
        start_date = date.fromisoformat(data["start_date"])
        end_date = date.fromisoformat(data["end_date"])
    except (TypeError, ValueError):
        return "Enter valid departure and return dates."
    if start_date < date.today(): return "Your departure date cannot be in the past."
    if end_date <= start_date: return "Your return date must be after your departure date."
    if (end_date - start_date).days > 30: return "Trips are capped at 30 days for now."

@app.get("/api/health")
def health():
    # Public and database-free: Render's health check, and the frontend's
    # wake-up ping that starts a sleeping free instance while the visitor is
    # still filling in the trip form.
    return jsonify(status="ok")

@app.get("/api/config")
def public_config():
    try: settings = clerk_settings()
    except ClerkAuthError as exc:
        app.logger.warning("Sign-in configuration error: %s", exc)
        return jsonify(error="Sign-in is not configured on this server."), 500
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
    # Sign-up is public and every plan spends model quota, so attempts (not
    # just successes) are capped per user per day, with an optional cap
    # across all users so throwaway accounts cannot drain the quota. The
    # check and the insert are one statement, so parallel requests cannot
    # slip past together. Days are IST, where the users are, not server time.
    if DAILY_PLAN_LIMIT > 0 or GLOBAL_DAILY_PLAN_LIMIT > 0:
        today = datetime.now(IST).date().isoformat()
        con = db()
        cur = con.execute(
            """INSERT INTO plan_attempts(user_id,created_at)
               SELECT ?,? WHERE
                 (?=0 OR (SELECT COUNT(*) FROM plan_attempts WHERE user_id=? AND substr(created_at,1,10)=?) < ?)
                 AND (?=0 OR (SELECT COUNT(*) FROM plan_attempts WHERE substr(created_at,1,10)=?) < ?)""",
            (user["id"], datetime.now(IST).isoformat(),
             DAILY_PLAN_LIMIT, user["id"], today, DAILY_PLAN_LIMIT,
             GLOBAL_DAILY_PLAN_LIMIT, today, GLOBAL_DAILY_PLAN_LIMIT))
        con.commit(); con.close()
        if cur.rowcount == 0:
            return jsonify(error="Today's trip plan limit has been reached. Please come back tomorrow."), 429
    try: result = plan(data)
    except (LLMServiceError, ValueError, KeyError, TypeError) as exc:
        # Detail (including the provider's own message) stays in the log;
        # the visitor gets a plain, honest sentence.
        app.logger.warning("Trip planning failed: %s", exc)
        return jsonify(error="The planner is busy right now. Please try again in a minute."), 503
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
