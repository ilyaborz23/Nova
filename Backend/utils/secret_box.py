from cryptography.fernet import InvalidToken
from utils.two_factor import _fernet

# Secrets of other systems (a Google refresh token, a webhook signing key) are kept encrypted in the DB,
# with the same key as the two-factor secrets (TOTP_ENCRYPTION_KEY).


def encrypt(text):
    return _fernet().encrypt(text.encode()).decode()


def decrypt(token):
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken:
        raise RuntimeError("Cannot read a saved secret: TOTP_ENCRYPTION_KEY was changed. Connect the integration again.")
