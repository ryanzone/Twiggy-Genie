"""Password hashing with argon2 (the salt is stored inside the hash string)."""

# argon2 is deliberately slow, so stolen hashes are expensive to guess.
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# One shared hasher with the library's recommended settings.
# The leading _ means: private to this file.
_hasher = PasswordHasher()


# Used at signup. The same password gives a different hash each time (random salt).
def hash_password(password: str) -> str:
    return _hasher.hash(password)


# Used at login: True if the password matches the stored hash.
def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    # A wrong password or a damaged hash is just "no", not a crash.
    except (VerificationError, InvalidHashError):
        return False
