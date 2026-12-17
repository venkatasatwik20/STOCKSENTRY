"""Alert workflow: open -> investigating -> resolved (with an outcome), and reopen."""
import logging

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth import current_user
from app.models import Alert, InventoryItem
from app.schemas import AlertUpdate, ItemOut
from app.services.analysis import current_run, item_with_recurrence, update_alert

router = APIRouter(prefix="/api/alerts", tags=["alerts"])
audit = logging.getLogger("stocksentry.audit")


@router.patch("/{alert_id}", response_model=ItemOut, dependencies=[Depends(current_user)])
def patch_alert(
    body: AlertUpdate,
    alert_id: int = Path(ge=1, le=2**31 - 1),
    db: Session = Depends(get_db),
):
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
    previous = alert.status
    update_alert(db, alert, body.status, body.resolution, body.note)
    audit.info("Alert %s (%s): %s -> %s%s", alert.id, item.product_id[:64], previous, body.status,
               f" ({body.resolution})" if body.resolution else "")
    db.refresh(item)
    return item_with_recurrence(db, item)
