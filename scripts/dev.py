"""Local dev server on http://localhost:8000 with auto-reload.

    python scripts/dev.py          # uses the local SQLite copy (data/fichua.db) — safe for test bookings
    python scripts/dev.py --prod   # uses DATABASE_URL from .env, i.e. the LIVE database (read carefully)
    python scripts/dev.py --ga=G-…  # shows the analytics consent banner, with a test property's ID
    python scripts/dev.py --port=8010  # another port: a second checkout (a git worktree) beside the first

.env holds the production DATABASE_URL (for scripts/import_excel.py and Vercel parity), so
without this launcher a local preview would read and write live data.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parent.parent

if "--prod" not in sys.argv:
    os.environ["DATABASE_URL"] = f"sqlite:///{(ROOT / 'data' / 'fichua.db').as_posix()}"
    # Local admin uses a local password, never the live one from .env.
    os.environ["ADMIN_PASSWORD"] = os.getenv("LOCAL_ADMIN_PASSWORD", "admin")
    # Local runs never charge real cards or message real phones.
    os.environ["STRIPE_SECRET_KEY"] = os.getenv("LOCAL_STRIPE_SECRET_KEY", "")
    # Mobile money only ever goes to PawaPay's sandbox from here: a live token from .env is refused there.
    os.environ["PAWAPAY_ENVIRONMENT"] = "sandbox"
    os.environ["WHATSAPP_TOKEN"] = os.getenv("LOCAL_WHATSAPP_TOKEN", "")
    # … or email real people: messages are printed in this console instead (the mailer's memory mode).
    os.environ["SMTP_URL"] = os.getenv("LOCAL_SMTP_URL", "memory://")
    os.environ.setdefault("MAIL_FROM", "Fichua <bookings@fichua.co>")
    # … or count visits in the real Google Analytics property, unless asked to (--ga=G-…, a test property).
    os.environ["GA_MEASUREMENT_ID"] = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--ga=")),
                                           os.getenv("LOCAL_GA_MEASUREMENT_ID", ""))

if __name__ == "__main__":
    os.chdir(ROOT)  # this checkout's code, .env and data/fichua.db, wherever it was started from
    port = int(next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--port=")), "8000"))
    uvicorn.run("fichua.main:app", host="127.0.0.1", port=port, reload=True, app_dir=str(ROOT))
