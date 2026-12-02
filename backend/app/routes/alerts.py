"""Alert workflow: open -> investigating -> resolved (with an outcome), and reopen."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Alert, InventoryItem
from app.schemas import AlertUpdate, ItemOut
from app.services.analysis import current_run, serialize_item, update_alert

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


@router.patch("/{alert_id}", response_model=ItemOut)
def patch_alert(alert_id: int, body: AlertUpdate, db: Session = Depends(get_db)):
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="This alert no longer exists. Refresh the page.")
    item: InventoryItem = alert.item
    run = current_run(db)
    if run is None or item.run_id != run.id:
        raise HTTPException(
            status_code=409, detail="This alert belongs to an older snapshot and can no longer be changed."
        )
    if body.status == "resolved" and body.resolution is None:
        raise HTTPException(status_code=422, detail="Choose an outcome before resolving the alert.")
    if body.status == "resolved" and body.resolution == "confirmed_loss" and not body.note:
        raise HTTPException(status_code=422, detail="Add a note describing the confirmed loss.")
    update_alert(db, alert, body.status, body.resolution, body.note)
    db.refresh(item)
    return serialize_item(item)
