import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AiNote, AuditEvent


def log_event(db: Session, entity_type: str, entity_id: int, action: str, payload: dict) -> None:
    db.add(
        AuditEvent(
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            payload_json=json.dumps(payload, default=str),
        )
    )
    db.commit()


def write_ai_note(db: Session, entity_type: str, entity_id: int, note: str) -> AiNote:
    row = AiNote(entity_type=entity_type, entity_id=entity_id, note=note)
    db.add(row)
    db.commit()
    db.refresh(row)
    log_event(db, entity_type, entity_id, "ai_note_written", {"note_id": row.id})
    return row


def get_audit_trail(db: Session, entity_type: str, entity_id: int) -> list[dict]:
    rows = db.scalars(
        select(AuditEvent)
        .where(AuditEvent.entity_type == entity_type, AuditEvent.entity_id == entity_id)
        .order_by(AuditEvent.created_at.asc())
    ).all()
    return [
        {
            "id": row.id,
            "action": row.action,
            "payload": json.loads(row.payload_json),
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]

