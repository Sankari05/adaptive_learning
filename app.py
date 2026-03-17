"""
CodeMaster – Flask + MongoDB Backend
=====================================
Run:
    pip install flask flask-cors pymongo bcrypt PyJWT python-dotenv
    python app.py

Env (.env):
    MONGO_URI=mongodb://localhost:27017
    JWT_SECRET=your-secret-key-here
    FLASK_ENV=development
"""

import os
import re
from datetime import datetime, timedelta, timezone
from functools import wraps

import bcrypt
import jwt
from bson import ObjectId
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from pymongo import MongoClient, DESCENDING

load_dotenv()

# ── App setup ─────────────────────────────────────────────────────────────────
app = Flask(
    __name__,
    static_folder=os.path.join(os.path.dirname(__file__), '..', 'frontend', 'static'),
    static_url_path='/static'
)
CORS(app, supports_credentials=True)

JWT_SECRET  = os.getenv('JWT_SECRET', 'codemaster-secret-change-in-prod')
JWT_EXPIRES = int(os.getenv('JWT_EXPIRES_HOURS', 72))   # hours

# ── MongoDB ────────────────────────────────────────────────────────────────────
MONGO_URI = os.getenv('MONGO_URI', 'mongodb://localhost:27017')
client = MongoClient(MONGO_URI)
db     = client['codemaster']

users_col      = db['users']          # user accounts
submissions_col = db['submissions']   # practice submissions
selftest_col   = db['selftest_results']  # self-test history
downloads_col  = db['downloads']      # offline downloads
leaderboard_col = db['leaderboard']   # scores / streaks
contest_col    = db['contest_participants']  # contest registrations

# Indexes
users_col.create_index('email', unique=True)
submissions_col.create_index([('user_id', 1), ('problem_id', 1)])
leaderboard_col.create_index([('score', DESCENDING)])


# ── Helpers ────────────────────────────────────────────────────────────────────
def _id(doc):
    """Convert ObjectId → string and remove _id for JSON responses."""
    if doc and '_id' in doc:
        doc['id'] = str(doc.pop('_id'))
    return doc


def make_token(user_id: str) -> str:
    payload = {
        'sub': user_id,
        'iat': datetime.now(timezone.utc),
        'exp': datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRES),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm='HS256')


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=['HS256'])
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def get_current_user():
    """Extract user from Authorization: Bearer <token> header."""
    auth = request.headers.get('Authorization', '')
    if not auth.startswith('Bearer '):
        return None
    token = auth.split(' ', 1)[1]
    payload = decode_token(token)
    if not payload:
        return None
    user = users_col.find_one({'_id': ObjectId(payload['sub'])})
    return user


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_current_user()
        if not user:
            return jsonify({'error': 'Unauthorized – please login'}), 401
        return f(user, *args, **kwargs)
    return decorated


def ok(data=None, status=200, **extra):
    body = {'success': True}
    if data is not None:
        body['data'] = data
    body.update(extra)
    return jsonify(body), status


def err(message, status=400):
    return jsonify({'success': False, 'error': message}), status


# ──────────────────────────────────────────────────────────────────────────────
# SERVE FRONTEND
# ──────────────────────────────────────────────────────────────────────────────
STATIC = app.static_folder


@app.route('/')
def index():
    return send_from_directory(STATIC, 'index.html')


@app.route('/<path:filename>')
def serve_static(filename):
    # API routes handled above; everything else → static file
    if filename.startswith('api/'):
        return err('Not found', 404)
    return send_from_directory(STATIC, filename)


# ══════════════════════════════════════════════════════════════════════════════
# AUTH ROUTES  /api/auth/* http://127.0.0.1:5000
# ══════════════════════════════════════════════════════════════════════════════

@app.route('/api/auth/register', methods=['POST'])
def register():
    """
    POST /api/auth/register
    Body: { name, email, password, goal? }
    Returns: { token, user }
    """
    data = request.get_json(silent=True) or {}
    name     = (data.get('name') or '').strip()
    email    = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    goal     = (data.get('goal') or '').strip()

    # Validation
    if not name:
        return err('Name is required')
    if not re.match(r'^\S+@\S+\.\S+$', email):
        return err('Invalid email address')
    if len(password) < 6:
        return err('Password must be at least 6 characters')

    # Duplicate check
    if users_col.find_one({'email': email}):
        return err('Email already registered', 409)

    pw_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    now = datetime.now(timezone.utc)

    result = users_col.insert_one({
        'name':       name,
        'email':      email,
        'password':   pw_hash,
        'goal':       goal,
        'level':      None,       # set after self-test
        'score':      0,
        'solved':     0,
        'streak':     0,
        'last_active': now,
        'joined':     now,
        'downloads':  0,
        'contests':   0,
    })
    uid   = str(result.inserted_id)
    token = make_token(uid)

    # Seed a leaderboard entry
    leaderboard_col.insert_one({
        'user_id':  uid,
        'name':     name,
        'email':    email,
        'score':    0,
        'solved':   0,
        'streak':   0,
        'updated':  now,
    })

    user_public = {
        'id': uid, 'name': name, 'email': email,
        'level': None, 'goal': goal, 'joined': now.isoformat(),
        'score': 0, 'solved': 0, 'streak': 0, 'downloads': 0,
    }
    return ok({'token': token, 'user': user_public}, 201)


@app.route('/api/auth/login', methods=['POST'])
def login():
    """
    POST /api/auth/login
    Body: { email, password }
    Returns: { token, user }
    """
    data = request.get_json(silent=True) or {}
    email    = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''

    if not email or not password:
        return err('Email and password are required')

    user = users_col.find_one({'email': email})
    if not user:
        return err('Invalid email or password', 401)

    if not bcrypt.checkpw(password.encode(), user['password'].encode()):
        return err('Invalid email or password', 401)

    uid   = str(user['_id'])
    token = make_token(uid)

    # Update last_active
    users_col.update_one({'_id': user['_id']}, {'$set': {'last_active': datetime.now(timezone.utc)}})

    user_public = {
        'id':       uid,
        'name':     user['name'],
        'email':    user['email'],
        'level':    user.get('level'),
        'goal':     user.get('goal', ''),
        'joined':   user.get('joined', datetime.now(timezone.utc)).isoformat(),
        'score':    user.get('score', 0),
        'solved':   user.get('solved', 0),
        'streak':   user.get('streak', 0),
        'downloads': user.get('downloads', 0),
        'contests': user.get('contests', 0),
    }
    return ok({'token': token, 'user': user_public})


@app.route('/api/auth/me', methods=['GET'])
@login_required
def me(current_user):
    """GET /api/auth/me — returns current user profile."""
    u = current_user
    return ok({
        'id':       str(u['_id']),
        'name':     u['name'],
        'email':    u['email'],
        'level':    u.get('level'),
        'goal':     u.get('goal', ''),
        'joined':   u.get('joined', datetime.now(timezone.utc)).isoformat(),
        'score':    u.get('score', 0),
        'solved':   u.get('solved', 0),
        'streak':   u.get('streak', 0),
        'downloads': u.get('downloads', 0),
        'contests': u.get('contests', 0),
    })


# ══════════════════════════════════════════════════════════════════════════════
# PROFILE ROUTES  /api/profile/*
# ══════════════════════════════════════════════════════════════════════════════

@app.route('/api/profile', methods=['PUT'])
@login_required
def update_profile(current_user):
    """
    PUT /api/profile
    Body: { name?, goal? }
    """
    data = request.get_json(silent=True) or {}
    updates = {}
    if data.get('name'):
        updates['name'] = data['name'].strip()
    if 'goal' in data:
        updates['goal'] = data['goal'].strip()

    if not updates:
        return err('Nothing to update')

    users_col.update_one({'_id': current_user['_id']}, {'$set': updates})

    # Also update leaderboard name if changed
    if 'name' in updates:
        leaderboard_col.update_one(
            {'user_id': str(current_user['_id'])},
            {'$set': {'name': updates['name']}}
        )
    return ok({'updated': list(updates.keys())})


# ══════════════════════════════════════════════════════════════════════════════
# SELF-TEST ROUTES  /api/selftest/*
# ══════════════════════════════════════════════════════════════════════════════

@app.route('/api/selftest/submit', methods=['POST'])
@login_required
def submit_selftest(current_user):
    """
    POST /api/selftest/submit
    Body: { score_pct, correct, total, level, strengths, weaknesses }
    Saves result and updates user level.
    """
    data = request.get_json(silent=True) or {}
    score_pct  = int(data.get('score_pct', 0))
    correct    = int(data.get('correct', 0))
    total      = int(data.get('total', 10))
    level      = data.get('level', 'intermediate')   # slow|intermediate|advanced
    strengths  = data.get('strengths', [])
    weaknesses = data.get('weaknesses', [])

    uid = str(current_user['_id'])
    now = datetime.now(timezone.utc)

    # Store result
    selftest_col.insert_one({
        'user_id':   uid,
        'score_pct': score_pct,
        'correct':   correct,
        'total':     total,
        'level':     level,
        'strengths': strengths,
        'weaknesses': weaknesses,
        'taken_at':  now,
    })

    # Update user level
    users_col.update_one(
        {'_id': current_user['_id']},
        {'$set': {'level': level, 'last_active': now}}
    )

    return ok({'level': level, 'score_pct': score_pct})


@app.route('/api/selftest/history', methods=['GET'])
@login_required
def selftest_history(current_user):
    """GET /api/selftest/history — last 10 test results."""
    uid = str(current_user['_id'])
    results = list(
        selftest_col.find({'user_id': uid}, {'_id': 0})
                    .sort('taken_at', DESCENDING)
                    .limit(10)
    )
    for r in results:
        if 'taken_at' in r:
            r['taken_at'] = r['taken_at'].isoformat()
    return ok(results)


# ══════════════════════════════════════════════════════════════════════════════
# PRACTICE ROUTES  /api/practice/*
# ══════════════════════════════════════════════════════════════════════════════

@app.route('/api/practice/submit', methods=['POST'])
@login_required
def submit_practice(current_user):
    """
    POST /api/practice/submit
    Body: { problem_id, problem_name, difficulty, topic, language, code, passed }
    Awards +10 points on pass.
    """
    data       = request.get_json(silent=True) or {}
    problem_id = data.get('problem_id', '')
    prob_name  = data.get('problem_name', '')
    difficulty = data.get('difficulty', 'easy')
    topic      = data.get('topic', '')
    language   = data.get('language', 'js')
    code       = data.get('code', '')
    passed     = bool(data.get('passed', False))

    uid = str(current_user['_id'])
    now = datetime.now(timezone.utc)
    points = 10 if passed else 0

    # Check if already solved (don't double-award points)
    already = submissions_col.find_one({
        'user_id': uid, 'problem_id': problem_id, 'passed': True
    })

    submissions_col.insert_one({
        'user_id':     uid,
        'problem_id':  problem_id,
        'problem_name': prob_name,
        'difficulty':  difficulty,
        'topic':       topic,
        'language':    language,
        'code':        code,
        'passed':      passed,
        'points':      points if not already else 0,
        'submitted_at': now,
    })

    if passed and not already:
        # Award points, increment solved, update streak
        users_col.update_one(
            {'_id': current_user['_id']},
            {'$inc': {'score': points, 'solved': 1},
             '$set': {'last_active': now}}
        )
        leaderboard_col.update_one(
            {'user_id': uid},
            {'$inc': {'score': points, 'solved': 1},
             '$set': {'updated': now}},
            upsert=True
        )

    updated_user = users_col.find_one({'_id': current_user['_id']})
    return ok({
        'passed':    passed,
        'points':    points if not already else 0,
        'new_score': updated_user.get('score', 0),
        'solved':    updated_user.get('solved', 0),
    })


@app.route('/api/practice/submissions', methods=['GET'])
@login_required
def my_submissions(current_user):
    """GET /api/practice/submissions — all submissions for this user."""
    uid = str(current_user['_id'])
    subs = list(
        submissions_col.find({'user_id': uid}, {'_id': 0, 'code': 0})
                        .sort('submitted_at', DESCENDING)
                        .limit(50)
    )
    for s in subs:
        if 'submitted_at' in s:
            s['submitted_at'] = s['submitted_at'].isoformat()
    return ok(subs)


# ══════════════════════════════════════════════════════════════════════════════
# DOWNLOADS (OFFLINE)  /api/downloads/*
# ══════════════════════════════════════════════════════════════════════════════

@app.route('/api/downloads', methods=['GET'])
@login_required
def get_downloads(current_user):
    """GET /api/downloads — all saved materials for this user."""
    uid = str(current_user['_id'])
    docs = list(downloads_col.find({'user_id': uid}, {'_id': 0}))
    for d in docs:
        if 'saved_at' in d:
            d['saved_at'] = d['saved_at'].isoformat()
    return ok(docs)


@app.route('/api/downloads', methods=['POST'])
@login_required
def save_download(current_user):
    """
    POST /api/downloads
    Body: { name, course, level }
    """
    data   = request.get_json(silent=True) or {}
    name   = (data.get('name') or '').strip()
    course = (data.get('course') or '').strip()
    level  = (data.get('level') or '').strip()

    if not name or not course:
        return err('name and course are required')

    uid = str(current_user['_id'])

    # Prevent duplicates
    if downloads_col.find_one({'user_id': uid, 'name': name, 'course': course}):
        return ok({'message': 'Already saved'})

    now = datetime.now(timezone.utc)
    downloads_col.insert_one({
        'user_id':  uid,
        'name':     name,
        'course':   course,
        'level':    level,
        'saved_at': now,
    })

    users_col.update_one({'_id': current_user['_id']}, {'$inc': {'downloads': 1}})
    return ok({'saved': True}, 201)


@app.route('/api/downloads/<name>', methods=['DELETE'])
@login_required
def delete_download(current_user, name):
    """DELETE /api/downloads/<name> — remove a saved material."""
    uid = str(current_user['_id'])
    result = downloads_col.delete_one({'user_id': uid, 'name': name})
    if result.deleted_count:
        users_col.update_one(
            {'_id': current_user['_id']},
            {'$inc': {'downloads': -1}}
        )
    return ok({'deleted': bool(result.deleted_count)})


# ══════════════════════════════════════════════════════════════════════════════
# LEADERBOARD  /api/leaderboard
# ══════════════════════════════════════════════════════════════════════════════

# Flags to track whether we've seeded demo data
_demo_seeded = False


def _seed_demo_leaderboard():
    """Insert demo leaderboard entries if collection is nearly empty."""
    global _demo_seeded
    if _demo_seeded:
        return
    _demo_seeded = True
    if leaderboard_col.count_documents({}) >= 5:
        return

    demo_names = [
        ('Alice Chen', '🇮🇳'), ('Bob Kumar', '🇺🇸'), ('Maria Garcia', '🇬🇧'),
        ('John Smith', '🇧🇷'), ('Priya Nair', '🇩🇪'), ('Wei Zhang', '🇯🇵'),
        ('Carlos López', '🇨🇳'), ('Fatima Al-Rashid', '🇫🇷'),
        ('Luca Rossi', '🇰🇷'), ('Aisha Johnson', '🇸🇬'),
        ('Ryan Park', '🇮🇳'), ('Ananya Iyer', '🇺🇸'),
        ('Tom Wilson', '🇬🇧'), ('Yuki Tanaka', '🇧🇷'),
        ('Nia Okafor', '🇩🇪'), ('Miguel Torres', '🇯🇵'),
        ('Emma Brown', '🇨🇳'), ('Raj Patel', '🇫🇷'),
        ('Sofia Andersson', '🇰🇷'), ('Kevin Osei', '🇸🇬'),
    ]
    import random
    for i, (name, flag) in enumerate(demo_names):
        leaderboard_col.update_one(
            {'email': f'demo{i}@codemaster.io'},
            {'$setOnInsert': {
                'user_id':  f'demo_{i}',
                'name':     name,
                'email':    f'demo{i}@codemaster.io',
                'flag':     flag,
                'score':    random.randint(200, 9000),
                'solved':   random.randint(5, 150),
                'streak':   random.randint(1, 60),
                'updated':  datetime.now(timezone.utc),
            }},
            upsert=True
        )


@app.route('/api/leaderboard', methods=['GET'])
def leaderboard():
    """
    GET /api/leaderboard?period=day|week|month
    Returns top 20 users sorted by score.
    """
    _seed_demo_leaderboard()
    period = request.args.get('period', 'day')

    # For a real app you'd filter by date range; here we just rank by score
    docs = list(
        leaderboard_col.find({}, {'_id': 0, 'password': 0})
                        .sort('score', DESCENDING)
                        .limit(20)
    )
    for i, d in enumerate(docs):
        d['rank'] = i + 1
        if 'updated' in d:
            d['updated'] = d['updated'].isoformat()
    return ok(docs)


# ══════════════════════════════════════════════════════════════════════════════
# CONTEST  /api/contest/*
# ══════════════════════════════════════════════════════════════════════════════

@app.route('/api/contest/join', methods=['POST'])
@login_required
def join_contest(current_user):
    """
    POST /api/contest/join
    Body: { contest_name }
    """
    data         = request.get_json(silent=True) or {}
    contest_name = (data.get('contest_name') or '').strip()
    if not contest_name:
        return err('contest_name is required')

    uid = str(current_user['_id'])
    now = datetime.now(timezone.utc)

    if contest_col.find_one({'user_id': uid, 'contest_name': contest_name}):
        return ok({'message': 'Already registered'})

    contest_col.insert_one({
        'user_id':      uid,
        'name':         current_user['name'],
        'contest_name': contest_name,
        'joined_at':    now,
    })
    users_col.update_one({'_id': current_user['_id']}, {'$inc': {'contests': 1}})
    leaderboard_col.update_one(
        {'user_id': uid},
        {'$inc': {'score': 5}, '$set': {'updated': now}},
        upsert=True
    )
    return ok({'joined': True, 'contest': contest_name}, 201)


@app.route('/api/contest/my', methods=['GET'])
@login_required
def my_contests(current_user):
    """GET /api/contest/my — all contests this user joined."""
    uid  = str(current_user['_id'])
    docs = list(contest_col.find({'user_id': uid}, {'_id': 0}))
    for d in docs:
        if 'joined_at' in d:
            d['joined_at'] = d['joined_at'].isoformat()
    return ok(docs)


# ══════════════════════════════════════════════════════════════════════════════
# STATS  /api/stats
# ══════════════════════════════════════════════════════════════════════════════

@app.route('/api/stats', methods=['GET'])
@login_required
def get_stats(current_user):
    """GET /api/stats — aggregated stats for the dashboard."""
    uid = str(current_user['_id'])
    u   = current_user

    # Count by topic
    pipeline = [
        {'$match': {'user_id': uid, 'passed': True}},
        {'$group': {'_id': '$topic', 'count': {'$sum': 1}}},
    ]
    topic_counts = {r['_id']: r['count'] for r in submissions_col.aggregate(pipeline)}

    return ok({
        'solved':      u.get('solved', 0),
        'score':       u.get('score', 0),
        'streak':      u.get('streak', 0),
        'downloads':   u.get('downloads', 0),
        'contests':    u.get('contests', 0),
        'level':       u.get('level'),
        'topic_counts': topic_counts,
    })


# ══════════════════════════════════════════════════════════════════════════════
# HEALTH CHECK
# ══════════════════════════════════════════════════════════════════════════════

@app.route('/api/health', methods=['GET'])
def health():
    try:
        client.admin.command('ping')
        db_status = 'connected'
    except Exception as e:
        db_status = f'error: {e}'
    return ok({'status': 'ok', 'mongodb': db_status})


# ── Run ────────────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    debug = os.getenv('FLASK_ENV', 'development') == 'development'
    print(f"\n  CodeMaster API  →  http://localhost:{port}")
    print(f"  Frontend        →  http://localhost:{port}/index.html")
    print(f"  MongoDB         →  {MONGO_URI}\n")
    app.run(host='0.0.0.0', port=port, debug=debug)
