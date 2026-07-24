from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import ProviderKey, User
from app.security.auth import get_current_user
from app.security.crypto import decrypt_key, encrypt_key

router = APIRouter(prefix="/api/keys", tags=["api-keys"])


class KeyCreateRequest(BaseModel):
    name: str
    provider: str
    api_key: str
    default_model: str = ""


class KeyResponse(BaseModel):
    id: int
    name: str
    provider: str
    key_preview: str
    default_model: str
    created_at: str

    class Config:
        from_attributes = True


@router.post("")
def create_key(
    payload: KeyCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    encrypted = encrypt_key(payload.api_key)
    key = ProviderKey(
        user_id=user.id,
        provider=payload.provider,
        encrypted_key=encrypted,
        default_model=payload.default_model or None,
    )
    db.add(key)
    db.commit()
    db.refresh(key)

    return {
        "id": key.id,
        "name": payload.name,
        "provider": key.provider,
        "key_preview": payload.api_key[:8] + "..." + payload.api_key[-4:],
        "default_model": key.default_model,
        "created_at": key.created_at.isoformat() if key.created_at else "",
    }


@router.get("")
def list_keys(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    keys = db.query(ProviderKey).filter(ProviderKey.user_id == user.id).all()
    result = []
    for k in keys:
        try:
            raw = decrypt_key(k.encrypted_key)
            preview = raw[:8] + "..." + raw[-4:]
        except Exception:
            preview = "••••••••"
        result.append({
            "id": k.id,
            "provider": k.provider,
            "key_preview": preview,
            "default_model": k.default_model,
            "created_at": k.created_at.isoformat() if k.created_at else "",
        })
    return result


@router.delete("/{key_id}")
def delete_key(
    key_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    key = db.query(ProviderKey).filter(
        ProviderKey.id == key_id,
        ProviderKey.user_id == user.id,
    ).first()
    if not key:
        raise HTTPException(status_code=404, detail="API key not found")
    db.delete(key)
    db.commit()
    return {"message": "API key deleted"}
