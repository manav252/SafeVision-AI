from fastapi import Depends, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .database import get_db
from .models import User, UserRole
from .security import decode_token

bearer_scheme = HTTPBearer()
optional_bearer_scheme = HTTPBearer(auto_error=False)


def current_user(
    credentials: HTTPAuthorizationCredentials = Security(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    try:
        payload = decode_token(credentials.credentials)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token") from exc
    user = db.query(User).filter(User.email == payload.get("sub")).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    return user


def require_roles(*roles: UserRole):
    def checker(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return user

    return checker



def optional_current_user(
    credentials: HTTPAuthorizationCredentials | None = Security(optional_bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    """Return the authenticated user if a valid token was sent, otherwise None."""
    if credentials is None:
        return None
    try:
        payload = decode_token(credentials.credentials)
    except ValueError:
        return None
    user = db.query(User).filter(User.email == payload.get("sub")).first()
    return user if user and user.is_active else None


def ensure_camera_exists(db: Session, camera_id) -> None:
    """Refuse events that point at a camera that does not exist (the foreign key would fail with a 500)."""
    from .models import Camera

    if camera_id is not None and db.get(Camera, camera_id) is None:
        raise HTTPException(status_code=422, detail="Unknown camera_id")
