from cryptography.fernet import Fernet

from app.config import settings

_fernet = Fernet(settings.encryption_master_key.encode())


def encrypt_key(raw_key: str) -> str:
    return _fernet.encrypt(raw_key.encode()).decode()


def decrypt_key(encrypted: str) -> str:
    return _fernet.decrypt(encrypted.encode()).decode()
