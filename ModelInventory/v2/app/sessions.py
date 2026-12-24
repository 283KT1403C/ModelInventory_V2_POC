"""Phiên đăng nhập: cookie chứa token ngẫu nhiên, DB chỉ lưu hash. TTL 8 giờ, idle 30 phút."""
import hashlib, time
import streamlit as st
import streamlit.components.v1 as components
from . import db
from .security import generate_session_token, hash_token

ABSOLUTE, IDLE, COOKIE = 8 * 3600, 30 * 60, "mi_session"


def _con():
    con = db._raw_connect()
    con.execute("""CREATE TABLE IF NOT EXISTS app_sessions(token_hash TEXT PRIMARY KEY, username TEXT NOT NULL,
        pw_mark TEXT NOT NULL, created REAL NOT NULL, seen REAL NOT NULL)""")
    return con


def _user(con, name):
    return con.execute("SELECT username,password,role,full_name,unit_id FROM users WHERE username=?", (name,)).fetchone()


def _mark(row):
    return hashlib.sha256(row["password"].encode()).hexdigest()


def create(username, now=None):
    now = now or time.time()
    token, con = generate_session_token(), _con()
    con.execute("INSERT INTO app_sessions VALUES(?,?,?,?,?)",
                (hash_token(token), username, _mark(_user(con, username)), now, now))
    con.commit(); con.close()
    return token


def validate(token, now=None):
    """Trả về user (role nạp lại từ DB) hoặc None; đổi/reset mật khẩu làm mất hiệu lực phiên."""
    now = now or time.time()
    con = _con()
    s = con.execute("SELECT * FROM app_sessions WHERE token_hash=?", (hash_token(token),)).fetchone()
    u = _user(con, s["username"]) if s else None
    ok = bool(u) and now - s["created"] < ABSOLUTE and now - s["seen"] < IDLE and _mark(u) == s["pw_mark"]
    if ok:
        con.execute("UPDATE app_sessions SET seen=? WHERE token_hash=?", (now, s["token_hash"]))
    else:
        con.execute("DELETE FROM app_sessions WHERE token_hash=?", (hash_token(token),))
    con.commit(); con.close()
    return dict(u) if ok else None


def revoke(token):
    con = _con()
    con.execute("DELETE FROM app_sessions WHERE token_hash=?", (hash_token(token or ""),))
    con.commit(); con.close()


def sync():
    """Gọi ở đầu mỗi lần chạy, trước màn hình đăng nhập."""
    ss = st.session_state
    try:
        cookie = st.context.cookies.get(COOKIE)
    except Exception:
        cookie = None
    token = ss.get("_token") or cookie
    if ss.get("user") and not ss.get("_token"):
        token = create(ss["user"])
    if not token:
        return
    u = validate(token)
    if not u:
        if ss.get("_token"):
            ss.clear()
        return
    ss.update(_token=token, user=u["username"], role=u["role"], full_name=u["full_name"], unit_id=u["unit_id"])
    components.html(f"<script>window.parent.document.cookie='{COOKIE}={token}; path=/; max-age={ABSOLUTE}; SameSite=Strict';</script>", height=0)
