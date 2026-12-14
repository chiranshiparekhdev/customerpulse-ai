from fastapi import APIRouter, Response, status

from app.api.deps import DbSession, InteractionAccessDep
from app.schemas.interaction import InteractionResponse, InteractionUpdate
from app.services import interaction as interaction_service

router = APIRouter(prefix="/interactions", tags=["interactions"])


@router.get("/{interaction_id}", response_model=InteractionResponse)
def get_interaction(access: InteractionAccessDep):
    return access.interaction


@router.patch("/{interaction_id}", response_model=InteractionResponse)
def update_interaction(body: InteractionUpdate, access: InteractionAccessDep, db: DbSession):
    return interaction_service.update_interaction(db, access.membership, access.interaction, body)


@router.delete("/{interaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_interaction(access: InteractionAccessDep, db: DbSession) -> Response:
    interaction_service.delete_interaction(db, access.membership, access.interaction)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
