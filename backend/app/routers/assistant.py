from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.assistant import AssistantIn, AssistantOut, answer, public_menu
from app.auth import require_customer
from app.database import get_db
from app.errors import RateLimitError
from app.models import Account

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/chat", response_model=AssistantOut)
def chat(
    payload: AssistantIn,
    request: Request,
    db: Session = Depends(get_db),
    account: Account = Depends(require_customer),
) -> AssistantOut:
    allowed, retry_after = request.app.state.assistant_limiter.hit(f"assistant:{account.id}", 20, 60)
    if not allowed:
        raise RateLimitError(retry_after)
    return answer(payload, public_menu(db))
