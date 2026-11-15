"""Configurações lidas das variáveis de ambiente."""
import logging
import os
import secrets

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv é opcional
    pass

log = logging.getLogger(__name__)


def _list(name: str) -> list[str]:
    return [x.strip().lower() for x in os.getenv(name, "").split(",") if x.strip()]


def normalize_db_url(url: str) -> str:
    """Render/Railway entregam 'postgres://...'; o SQLAlchemy quer 'postgresql+psycopg://'."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def load_config() -> dict:
    secret = os.getenv("SECRET_KEY")
    if not secret:
        log.warning("SECRET_KEY não definida: usando uma chave temporária (logins caem a cada reinício).")
        secret = secrets.token_hex(32)
    return {
        "SECRET_KEY": secret,
        "DATABASE_URL": normalize_db_url(os.getenv("DATABASE_URL", "sqlite:///portal.db")),
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": os.getenv("APP_URL", "").startswith("https://"),
        "PERMANENT_SESSION_LIFETIME": 60 * 60 * 24 * 30,
        "COURSE_NAME": os.getenv("COURSE_NAME", "Aprendizagem de Alta Performance"),
        "COURSE_TAGLINE": os.getenv("COURSE_TAGLINE",
                                    "Aprenda mais em menos tempo. Leia mais rápido, memorize melhor e estude "
                                    "de forma inteligente."),
        # carga horária do certificado (2 encontros de 3h ou 3 encontros de 2h = 6h)
        "CERT_HOURS": os.getenv("CERT_HOURS", "6"),
        "TEACHER_NAME": os.getenv("TEACHER_NAME", "Fernando Gasparetto"),
        "TEACHER_TITLE": os.getenv("TEACHER_TITLE", "Master Practitioner"),
        "SUPPORT_WHATSAPP": os.getenv("SUPPORT_WHATSAPP", "5512981331775"),
        "ADMIN_EMAILS": _list("ADMIN_EMAILS"),
        "ADMIN_INITIAL_PASSWORD": os.getenv("ADMIN_INITIAL_PASSWORD", ""),
    }
