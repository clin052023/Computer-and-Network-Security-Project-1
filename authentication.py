'''
 -----------------------------------
|         authentication.py         |
|               ---                 |
|       Account Verification        |
 -----------------------------------

Helper file to verify password hashes and access tokens.
'''

from pwdlib import PasswordHash
import os
import jwt
from datetime import datetime, timedelta, timezone

# Create the password hashing tool using Argon2
password_hash = PasswordHash.recommended()


# Convert a plaintext password into a secure hash
def hash_password(password):
    return password_hash.hash(password)


# Check whether a password matches its stored hash
def verify_password(password, stored_hash):
    return password_hash.verify(password, stored_hash)


# Secret key used to sign login tokens
SECRET_KEY = os.environ.get("SECRET_KEY")


def create_access_token(username):
    """Create a JWT for an authenticated user."""
    if not SECRET_KEY:
        raise RuntimeError("SECRET_KEY environment variable is not set.")

    expiration = datetime.now(timezone.utc) + timedelta(minutes=30)

    token_data = {
        "sub": username,
        "exp": expiration
    }

    return jwt.encode(token_data, SECRET_KEY, algorithm="HS256")


def verify_access_token(token):
    """Verify a JWT and return the username if valid."""
    if not SECRET_KEY:
        raise RuntimeError("SECRET_KEY environment variable is not set.")

    try:
        token_data = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=["HS256"]
        )

        return token_data.get("sub")

    except jwt.InvalidTokenError:
        return None


