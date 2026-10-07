"""YAML contract creation and versioned read endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_db_session
from app.auth import require_roles
from app.models import ContractRecord
from app.quality.contracts import ContractError, parse_contract_yaml
from app.repositories.records import ContractRepository
from app.schemas.contracts import ContractRead

router = APIRouter(prefix="/contracts", tags=["contracts"])
YAML_CONTENT_TYPES = {"application/yaml", "application/x-yaml", "text/yaml"}


def _contract_response(record: ContractRecord) -> ContractRead:
    return ContractRead.model_validate(
        {**record.__dict__, "spec": parse_contract_yaml(record.content).spec}
    )


@router.post("", response_model=ContractRead, status_code=status.HTTP_201_CREATED)
async def create_contract(
    request: Request,
    session: Session = Depends(get_db_session),
    _user=Depends(require_roles("Admin")),
) -> ContractRead:
    """Validate and persist the exact YAML source as a new named contract version."""
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if content_type not in YAML_CONTENT_TYPES:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Send contract YAML as text/yaml"
        )
    try:
        source = (await request.body()).decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Contract YAML must be UTF-8"
        ) from exc
    try:
        loaded = parse_contract_yaml(source)
    except ContractError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc

    try:
        with session.begin():
            record = ContractRepository(session).add(loaded.spec.name, source, loaded.sha256)
            response = _contract_response(record)
    except IntegrityError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Contract version already exists") from exc
    return response


@router.get("", response_model=list[ContractRead])
def list_contracts(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db_session),
) -> list[ContractRead]:
    """List immutable contract versions with their validated specifications."""
    return [
        _contract_response(item)
        for item in ContractRepository(session).list(limit=limit, offset=offset)
    ]


@router.get("/{name}", response_model=ContractRead)
def get_latest_contract(name: str, session: Session = Depends(get_db_session)) -> ContractRead:
    """Return the latest stored version for a contract name."""
    record = ContractRepository(session).latest(name)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Contract not found")
    return _contract_response(record)


@router.get("/{name}/versions/{version}", response_model=ContractRead)
def get_contract_version(
    name: str, version: int, session: Session = Depends(get_db_session)
) -> ContractRead:
    """Return one immutable contract version by its stored version number."""
    record = ContractRepository(session).get_version(name, version)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Contract version not found")
    return _contract_response(record)
