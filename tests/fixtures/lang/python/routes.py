"""FastAPI routes. Traps: multi-line decorators and dependency defaults."""

from fastapi import APIRouter, Depends

router = APIRouter(prefix="/users", tags=["users"])


def get_db():
    yield None


@router.get(
    "/{user_id}",
    response_model=dict,
)
async def read_user(user_id: int, db=Depends(get_db)) -> dict:
    return {"id": user_id}


@router.post("/", status_code=201)
async def create_user(payload: dict, db=Depends(get_db)) -> dict:
    return payload
