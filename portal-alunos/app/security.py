"""Login, proteção de formulários (CSRF) e limite de tentativas."""
import secrets
import threading
import time
from collections import defaultdict, deque
from functools import wraps

from flask import abort, current_app, g, redirect, request, session, url_for

from .models import User

# sem caracteres confusos (0/O, 1/l/I)
_ALPHABET = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_password(length: int = 8) -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(length))


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


_PARTICLES = {"da", "de", "do", "das", "dos", "e"}


def format_name(name: str) -> str:
    words = " ".join((name or "").split()).split(" ")
    out = [w.lower() if i and w.lower() in _PARTICLES else w[:1].upper() + w[1:].lower()
           for i, w in enumerate(words)]
    return " ".join(out).strip()[:255]


# ---------- sessão ----------
def _pw_fingerprint(user: User) -> str:
    # muda quando a senha muda: derruba sessões antigas
    return user.password_hash[-16:]


def login_user(user: User) -> None:
    session.clear()
    session.permanent = True
    session["uid"] = user.id
    session["pv"] = _pw_fingerprint(user)


def logout_user() -> None:
    session.clear()


def load_current_user() -> None:
    g.user = None
    uid = session.get("uid")
    if not uid:
        return
    user = current_app.db.session.get(User, uid)
    if user is None or not user.active or session.get("pv") != _pw_fingerprint(user):
        session.clear()
        return
    g.user = user


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if g.get("user") is None:
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapper


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if not g.user.is_admin:
            abort(404)
        return view(*args, **kwargs)
    return wrapper


# ---------- CSRF ----------
def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(24)
    return session["csrf"]


def check_csrf() -> None:
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    sent = request.form.get("csrf", "")
    if not sent or not secrets.compare_digest(sent, session.get("csrf", "")):
        abort(400, "Formulário expirado. Volte, atualize a página e tente de novo.")


# ---------- limite de tentativas ----------
class RateLimiter:
    def __init__(self, max_hits: int, window_seconds: int):
        self.max_hits, self.window = max_hits, window_seconds
        self.hits: dict[str, deque] = defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self.lock:
            q = self.hits[key]
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= self.max_hits:
                return False
            q.append(now)
            return True

    def reset(self) -> None:
        with self.lock:
            self.hits.clear()


login_limiter = RateLimiter(10, 15 * 60)
