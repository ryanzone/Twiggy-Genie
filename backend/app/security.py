"""Password hashing with argon2 (the salt is stored inside the hash string)."""

# A safe tool for scrambling passwords.
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# The password scrambler.
_hasher = PasswordHasher()


# Scramble a password before saving it.
def hash_password(password: str) -> str:
    return _hasher.hash(password)


# Check a password at login.
def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    # Wrong password: just answer no.
    except (VerificationError, InvalidHashError):
        return False
