from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.dependencies import get_current_user, get_db
from app.core.errors import AppError
from app.core.rate_limit import login_limiter
from app.core.security import create_access_token, verify_password
from app.models.orm.users import User
from app.models.schemas.auth import CurrentUserResponse, LoginRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(
    req: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"{client_ip}:{req.email.lower()}"
    login_limiter.check(rate_key)

    user = db.query(User).filter(User.email == req.email.lower()).first()

    # Generic error for any failure (no hint whether email or password was wrong or user inactive)
    if not user or not verify_password(req.password, user.password_hash) or not user.is_active:
        raise AppError(
            code="UNAUTHORIZED",
            message="Invalid email or password",
            status_code=401,
        )

    settings = get_settings()
    token = create_access_token(
        data={
            "sub": str(user.id),
            "email": user.email,
            "role": user.role,
        }
    )
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.JWT_EXPIRE_MINUTES * 60,
    )


@router.get("/me", response_model=CurrentUserResponse)
def get_me(current_user: User = Depends(get_current_user)) -> CurrentUserResponse:
    return CurrentUserResponse.model_validate(current_user)
