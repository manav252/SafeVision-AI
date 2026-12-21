from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import optional_current_user
from ..models import User, UserRole
from ..schemas import Token, UserCreate, UserRead
from ..security import create_access_token, hash_password, verify_password

router = APIRouter()
_DUMMY_HASH = hash_password("not-a-real-password")


@router.post("/register", response_model=UserRead)
def register_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    requester: User | None = Depends(optional_current_user),
) -> User:
    email = payload.email.strip().lower()
    if find_user_by_email(db, email):
        raise HTTPException(status_code=409, detail="Email already registered")

    role = payload.role or UserRole.viewer
    # Self-registration only creates viewers. Elevated roles need an admin token,
    # except for the very first account, which bootstraps the installation.
    is_first_user = db.query(User).first() is None
    if role != UserRole.viewer and not is_first_user:
        if requester is None or requester.role != UserRole.admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an admin can create users with elevated roles",
            )

    user = User(
        email=email,
        full_name=payload.full_name,
        role=role,
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # Registered by a concurrent request after the check above.
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already registered") from None
    db.refresh(user)
    return user


@router.post("/login", response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)) -> Token:
    user = find_user_by_email(db, form.username)
    if not user:
        # Spend the same bcrypt time as a real check so response times don't
        # reveal which emails have accounts.
        verify_password(form.password, _DUMMY_HASH)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not verify_password(form.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")
    return Token(access_token=create_access_token(user.email, user.role.value))


def find_user_by_email(db: Session, email: str) -> User | None:
    """Look up a user ignoring case, so "Admin@Plant.com" and "admin@plant.com" are one account."""
    return db.query(User).filter(func.lower(User.email) == email.strip().lower()).first()
