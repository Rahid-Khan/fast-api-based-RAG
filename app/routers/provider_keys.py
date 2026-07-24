from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import ProviderKey, User
from app.security.auth import get_current_user
from app.security.crypto import decrypt_key, encrypt_key
from app.services.llm_factory import DEFAULT_MODELS, Provider

router = APIRouter(prefix="/settings/providers", tags=["provider-keys"])


class ProviderKeyUpsertRequest(BaseModel):
    provider: str
    api_key: str
    default_model: str = ""


@router.get("")
def list_providers(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    keys = db.query(ProviderKey).filter(ProviderKey.user_id == user.id).all()
    by_provider = {k.provider: k for k in keys}

    result = []
    for p in Provider:
        pk = by_provider.get(p.value)
        if pk:
            try:
                raw = decrypt_key(pk.encrypted_key)
                preview = "..." + raw[-4:]
            except Exception:
                preview = "••••"
            result.append({
                "provider": p.value,
                "connected": True,
                "key_preview": preview,
                "default_model": pk.default_model or DEFAULT_MODELS.get(p, ""),
                "created_at": pk.created_at.isoformat() if pk.created_at else "",
            })
        else:
            result.append({
                "provider": p.value,
                "connected": False,
                "key_preview": "",
                "default_model": DEFAULT_MODELS.get(p, ""),
                "created_at": "",
            })
    return result


@router.post("")
def upsert_provider_key(
    payload: ProviderKeyUpsertRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    # Validate provider
    valid_providers = {p.value for p in Provider}
    if payload.provider not in valid_providers:
        raise HTTPException(status_code=400, detail=f"Invalid provider. Must be one of: {sorted(valid_providers)}")

    # Upsert: delete existing for this provider, insert new
    existing = db.query(ProviderKey).filter(
        ProviderKey.user_id == user.id,
        ProviderKey.provider == payload.provider,
    ).first()
    if existing:
        db.delete(existing)
        db.commit()

    encrypted = encrypt_key(payload.api_key)
    pk = ProviderKey(
        user_id=user.id,
        provider=payload.provider,
        encrypted_key=encrypted,
        default_model=payload.default_model or None,
    )
    db.add(pk)
    db.commit()
    db.refresh(pk)

    try:
        raw = decrypt_key(pk.encrypted_key)
        preview = "..." + raw[-4:]
    except Exception:
        preview = "••••"

    return {
        "provider": pk.provider,
        "connected": True,
        "key_preview": preview,
        "default_model": pk.default_model or DEFAULT_MODELS.get(Provider(payload.provider), ""),
    }


@router.delete("/{provider}")
def delete_provider_key(
    provider: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    pk = db.query(ProviderKey).filter(
        ProviderKey.user_id == user.id,
        ProviderKey.provider == provider,
    ).first()
    if not pk:
        raise HTTPException(status_code=404, detail="Provider key not found")
    db.delete(pk)
    db.commit()
    return {"message": f"{provider} key deleted"}
