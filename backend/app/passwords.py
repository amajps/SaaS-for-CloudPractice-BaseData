import hashlib
import hmac
import secrets


def derive(password, salt):
    return hashlib.scrypt(
        password.encode(), salt=salt, n=2**15, r=8, p=3, dklen=32, maxmem=64 * 1024**2
    )


def hash_password(password):
    salt = secrets.token_bytes(16)
    return f"scrypt${salt.hex()}${derive(password, salt).hex()}"


def verify_password(password, stored):
    _, salt, expected = stored.split("$")
    return hmac.compare_digest(derive(password, bytes.fromhex(salt)), bytes.fromhex(expected))
