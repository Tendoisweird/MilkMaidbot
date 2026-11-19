import sqlite3
from datetime import datetime, timedelta, timezone
from config import DB_PATH, SUBSCRIPTION_DAYS


def utc_now():
    return datetime.now(timezone.utc)


def iso_now():
    return utc_now().isoformat()


def connect():
    db = sqlite3.connect(DB_PATH, timeout=30)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def initialize_database():
    with connect() as db:
        db.execute("""
        CREATE TABLE IF NOT EXISTS subscribers (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            started_at TEXT,
            expires_at TEXT,
            status TEXT NOT NULL DEFAULT 'pending',
            renewal_method TEXT,
            renewal_status TEXT NOT NULL DEFAULT 'none',
            renewal_requested_at TEXT,
            reminder_25_sent INTEGER NOT NULL DEFAULT 0,
            reminder_29_sent INTEGER NOT NULL DEFAULT 0
        )
        """)
        db.execute("""
        CREATE TABLE IF NOT EXISTS payment_intents (
            payload TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            username TEXT,
            first_name TEXT,
            amount INTEGER NOT NULL,
            currency TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL
        )
        """)
        db.execute("""
        CREATE TABLE IF NOT EXISTS payments (
            charge_id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            payload TEXT NOT NULL,
            amount INTEGER NOT NULL,
            currency TEXT NOT NULL,
            paid_at TEXT NOT NULL,
            invite_status TEXT NOT NULL DEFAULT 'pending',
            invite_delivered_at TEXT
        )
        """)
        # Migrate databases created by earlier versions of this bot.
        columns = {r["name"] for r in db.execute("PRAGMA table_info(subscribers)")}
        additions = {
            "renewal_method": "TEXT",
            "renewal_status": "TEXT NOT NULL DEFAULT 'none'",
            "renewal_requested_at": "TEXT",
            "reminder_25_sent": "INTEGER NOT NULL DEFAULT 0",
            "reminder_29_sent": "INTEGER NOT NULL DEFAULT 0",
        }
        for name, definition in additions.items():
            if name not in columns:
                db.execute(f"ALTER TABLE subscribers ADD COLUMN {name} {definition}")
        payment_columns = {r['name'] for r in db.execute('PRAGMA table_info(payments)')}
        if 'invite_status' not in payment_columns:
            db.execute("ALTER TABLE payments ADD COLUMN invite_status TEXT NOT NULL DEFAULT 'delivered'")
        if 'invite_delivered_at' not in payment_columns:
            db.execute('ALTER TABLE payments ADD COLUMN invite_delivered_at TEXT')


def get_subscriber(user_id):
    with connect() as db:
        row = db.execute("SELECT * FROM subscribers WHERE user_id=?", (int(user_id),)).fetchone()
        return dict(row) if row else None


def all_subscribers():
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM subscribers ORDER BY expires_at DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def create_payment_intent(payload, user_id, username, first_name, amount):
    with connect() as db:
        db.execute("""
            INSERT INTO payment_intents
            (payload, user_id, username, first_name, amount, currency, status, created_at)
            VALUES (?, ?, ?, ?, ?, 'XTR', 'pending', ?)
        """, (payload, int(user_id), username, first_name, int(amount), iso_now()))


def get_payment_intent(payload):
    with connect() as db:
        row = db.execute(
            "SELECT * FROM payment_intents WHERE payload=?", (payload,)
        ).fetchone()
        return dict(row) if row else None


def activate_paid_subscription(user_id, username, first_name, payload, charge_id, amount):
    """Atomically record a Stars payment and activate/extend the subscription once."""
    now = utc_now()
    with connect() as db:
        existing_payment = db.execute(
            "SELECT charge_id FROM payments WHERE charge_id=?", (charge_id,)
        ).fetchone()
        if existing_payment:
            return "duplicate"

        intent = db.execute(
            "SELECT * FROM payment_intents WHERE payload=?", (payload,)
        ).fetchone()
        if not intent or intent["status"] != "pending":
            return "invalid"
        if int(intent["user_id"]) != int(user_id) or int(intent["amount"]) != int(amount):
            return "invalid"

        sub = db.execute(
            "SELECT * FROM subscribers WHERE user_id=?", (int(user_id),)
        ).fetchone()
        if sub and sub["expires_at"]:
            try:
                old_expiry = datetime.fromisoformat(sub["expires_at"])
            except (TypeError, ValueError):
                old_expiry = now
            base = max(now, old_expiry)
        else:
            base = now
        new_expiry = base + timedelta(days=SUBSCRIPTION_DAYS)

        db.execute("""
            INSERT INTO payments
            (charge_id, user_id, payload, amount, currency, paid_at, invite_status)
            VALUES (?, ?, ?, ?, 'XTR', ?, 'pending')
        """, (charge_id, int(user_id), payload, int(amount), now.isoformat()))
        db.execute("""
            INSERT INTO subscribers
            (user_id, username, first_name, started_at, expires_at, status,
             renewal_method, renewal_status, renewal_requested_at,
             reminder_25_sent, reminder_29_sent)
            VALUES (?, ?, ?, ?, ?, 'active', NULL, 'approved', NULL, 0, 0)
            ON CONFLICT(user_id) DO UPDATE SET
                username=excluded.username,
                first_name=excluded.first_name,
                started_at=CASE
                    WHEN subscribers.expires_at IS NULL OR subscribers.expires_at <= ?
                    THEN excluded.started_at ELSE subscribers.started_at END,
                expires_at=excluded.expires_at,
                status='active',
                renewal_method=NULL,
                renewal_status='approved',
                renewal_requested_at=NULL,
                reminder_25_sent=0,
                reminder_29_sent=0
        """, (
            int(user_id), username, first_name, now.isoformat(), new_expiry.isoformat(),
            now.isoformat()
        ))
        db.execute(
            "UPDATE payment_intents SET status='paid' WHERE payload=?", (payload,)
        )
    return "success"



def pending_invite_delivery(user_id):
    """Return a paid transaction still awaiting its invite."""
    with connect() as db:
        row = db.execute(
            "SELECT charge_id, user_id FROM payments WHERE user_id=? AND invite_status='pending' ORDER BY paid_at DESC LIMIT 1",
            (int(user_id),)
        ).fetchone()
        return dict(row) if row else None


def mark_invite_delivered(charge_id):
    """Mark the invite as delivered after Telegram accepts the message."""
    with connect() as db:
        cur = db.execute(
            "UPDATE payments SET invite_status='delivered', invite_delivered_at=? WHERE charge_id=? AND invite_status='pending'",
            (iso_now(), charge_id)
        )
        return cur.rowcount == 1


def request_manual_renewal(user_id, username=None, first_name=None):
    now = utc_now()
    with connect() as db:
        row = db.execute(
            "SELECT * FROM subscribers WHERE user_id=?", (int(user_id),)
        ).fetchone()
        if row:
            if row["renewal_status"] == "pending":
                return "already_pending"
            db.execute("""
                UPDATE subscribers SET username=?, first_name=?,
                renewal_method='manual', renewal_status='pending',
                renewal_requested_at=? WHERE user_id=?
            """, (username, first_name, now.isoformat(), int(user_id)))
        else:
            db.execute("""
                INSERT INTO subscribers
                (user_id, username, first_name, started_at, expires_at, status,
                 renewal_method, renewal_status, renewal_requested_at)
                VALUES (?, ?, ?, ?, ?, 'pending', 'manual', 'pending', ?)
            """, (
                int(user_id), username, first_name, now.isoformat(),
                now.isoformat(), now.isoformat()
            ))
    return "created"


def pending_manual_renewals():
    with connect() as db:
        rows = db.execute("""
            SELECT * FROM subscribers
            WHERE renewal_method='manual' AND renewal_status='pending'
            ORDER BY renewal_requested_at
        """).fetchall()
        return [dict(r) for r in rows]


def approve_manual_renewal(user_id):
    now = utc_now()
    with connect() as db:
        row = db.execute(
            "SELECT * FROM subscribers WHERE user_id=?", (int(user_id),)
        ).fetchone()
        if not row or row["renewal_method"] != "manual" or row["renewal_status"] != "pending":
            return False
        try:
            old_expiry = datetime.fromisoformat(row["expires_at"]) if row["expires_at"] else now
        except ValueError:
            old_expiry = now
        new_expiry = max(now, old_expiry) + timedelta(days=SUBSCRIPTION_DAYS)
        db.execute("""
            UPDATE subscribers SET expires_at=?, status='active',
            renewal_method=NULL, renewal_status='approved',
            renewal_requested_at=NULL, reminder_25_sent=0, reminder_29_sent=0
            WHERE user_id=?
        """, (new_expiry.isoformat(), int(user_id)))
    return True


def reject_manual_renewal(user_id):
    with connect() as db:
        cur = db.execute("""
            UPDATE subscribers SET renewal_method=NULL, renewal_status='rejected',
            renewal_requested_at=NULL
            WHERE user_id=? AND renewal_method='manual' AND renewal_status='pending'
        """, (int(user_id),))
        return cur.rowcount == 1


def due_reminders():
    now = utc_now()
    results = []
    with connect() as db:
        rows = db.execute("""
            SELECT user_id, expires_at, reminder_25_sent, reminder_29_sent
            FROM subscribers WHERE status='active'
        """).fetchall()
        for row in rows:
            try:
                expiry = datetime.fromisoformat(row["expires_at"])
            except (TypeError, ValueError):
                continue
            remaining = (expiry - now).total_seconds()
            if 0 < remaining <= 5 * 86400 and remaining > 86400 and not row["reminder_25_sent"]:
                results.append((row["user_id"], 25))
            elif 0 < remaining <= 86400 and not row["reminder_29_sent"]:
                results.append((row["user_id"], 29))
    return results


def mark_reminder_sent(user_id, day):
    column = {25: "reminder_25_sent", 29: "reminder_29_sent"}.get(int(day))
    if not column:
        raise ValueError("Unsupported reminder day")
    with connect() as db:
        db.execute(f"UPDATE subscribers SET {column}=1 WHERE user_id=?", (int(user_id),))


def expired_subscribers():
    now = iso_now()
    with connect() as db:
        rows = db.execute("""
            SELECT user_id FROM subscribers
            WHERE status='active' AND expires_at <= ?
        """, (now,)).fetchall()
        return [r["user_id"] for r in rows]


def mark_expired(user_id):
    with connect() as db:
        db.execute(
            "UPDATE subscribers SET status='expired' WHERE user_id=? AND status='active'",
            (int(user_id),)
        )


def counts():
    with connect() as db:
        active = db.execute("SELECT COUNT(*) n FROM subscribers WHERE status='active'").fetchone()["n"]
        expired = db.execute("SELECT COUNT(*) n FROM subscribers WHERE status='expired'").fetchone()["n"]
        pending = db.execute("""
            SELECT COUNT(*) n FROM subscribers
            WHERE renewal_method='manual' AND renewal_status='pending'
        """).fetchone()["n"]
        total = db.execute("SELECT COUNT(*) n FROM subscribers").fetchone()["n"]
    return {"active": active, "expired": expired, "pending": pending, "total": total}
