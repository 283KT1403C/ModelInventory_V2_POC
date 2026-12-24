import base64
import hashlib
import hmac
import re
import secrets

SCRYPT_N = 16384  # 2**14
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32
SALT_BYTES = 16
HASH_PREFIX = "scrypt"
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128


def is_password_hashed(stored_value):
    if not isinstance(stored_value, str):
        return False
    parts = stored_value.split("$")
    return len(parts) == 6 and parts[0] == HASH_PREFIX


def validate_password_policy(password):
    if not isinstance(password, str):
        return False, "Mật khẩu không hợp lệ."
    if len(password) < MIN_PASSWORD_LENGTH:
        return False, f"Mật khẩu phải có ít nhất {MIN_PASSWORD_LENGTH} ký tự."
    if len(password) > MAX_PASSWORD_LENGTH:
        return False, f"Mật khẩu không được vượt quá {MAX_PASSWORD_LENGTH} ký tự."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return False, "Mật khẩu phải bao gồm cả chữ cái và chữ số."
    return True, ""


def hash_password(password):
    if not isinstance(password, str) or not password:
        raise ValueError("Mật khẩu không được để trống.")
    salt = secrets.token_bytes(SALT_BYTES)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
    )
    salt_b64 = base64.b64encode(salt).decode("ascii")
    dk_b64 = base64.b64encode(derived).decode("ascii")
    return f"{HASH_PREFIX}${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt_b64}${dk_b64}"


def verify_password(password, stored_hash):
    """Chỉ chấp nhận mật khẩu đã băm scrypt; tuyệt đối từ chối plaintext."""
    if not isinstance(password, str) or not is_password_hashed(stored_hash):
        return False
    try:
        _, n_s, r_s, p_s, salt_b64, dk_b64 = stored_hash.split("$")
        n, r, p = int(n_s), int(r_s), int(p_s)
        salt = base64.b64decode(salt_b64.encode("ascii"))
        expected = base64.b64decode(dk_b64.encode("ascii"))
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=n,
            r=r,
            p=p,
            dklen=len(expected),
        )
        return hmac.compare_digest(derived, expected)
    except Exception:
        return False


def generate_session_token():
    return secrets.token_urlsafe(32)


def hash_token(raw_token):
    return hashlib.sha256(str(raw_token).encode("utf-8")).hexdigest()
