from datetime import datetime, timedelta
import os
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.jobstores.base import JobLookupError
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from db.database import get_db
from db.models import Remainder
from notification.notify import send_remainder
from dotenv import load_dotenv
load_dotenv()
from pydantic import BaseModel

class ScheduleReminderRequest(BaseModel):
    id: int
IST = ZoneInfo("Asia/Kolkata")
def to_local_time(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=IST)
    return dt.astimezone(IST)

def is_past_date(date):
    return to_local_time(date) <= datetime.now(IST)
db_url = os.environ["DATABASE_URL"]


jobstores = {
    "default":SQLAlchemyJobStore(
        url=db_url, 
        engine_options={
            "pool_pre_ping": True,
            "pool_recycle": 300,
        })
}

scheduler = BackgroundScheduler(
    jobstores=jobstores,
    timezone=IST,
    job_defaults={
        "misfire_grace_time": 600,   # still run if up to 10 minutes late
        "coalesce": True,            # if several runs were missed, run once
    },
)
router = APIRouter()
def start_scheduler():
    if not scheduler.running:
        scheduler.start()
        print("Scheduler started")
    
    print("Scheduler running:", scheduler.running)
        
def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown()
        print("Scheduler stopped")
        
@router.post("/internal/schedule_reminder")
def schedule_remainder(payload:ScheduleReminderRequest, db:Session = Depends(get_db)):
    remainder_id = payload.id
    remainder = db.query(Remainder).filter(Remainder.id == remainder_id).first()
    if not remainder:
        return JSONResponse(
            status_code=404,
            content={
            "message":"Remainder not found",
        })
    rid = remainder.id
    time = to_local_time(remainder.remainder_time)
    now = datetime.now(IST)
    
    #AT that time
    scheduler.add_job(
            send_remainder,
            trigger="date",
            run_date = time,
            args = [rid,"at_time"],
            id = f"remainder:{rid}:at_time",
            replace_existing=True
        )
    #Before 2 hours
    hour2_before = time - timedelta(hours=2)
    if hour2_before>=now:
        scheduler.add_job(
            send_remainder,
            trigger="date",
            run_date = hour2_before,
            args = [rid,"before_2_hours"],
            id = f"remainder:{rid}:before_2_hours",
            replace_existing=True
        )
    else:
        remove_job_if_exists(f"remainder:{rid}:before_2_hours")
    #1 day before
    day_before = time - timedelta(days=1)
    if day_before>=now:
        scheduler.add_job(
            send_remainder,
            trigger="date",
            run_date = day_before,
            args = [rid,"before_1_day"],
            id = f"remainder:{rid}:before_1_day",
            replace_existing=True
        )
    else:
        remove_job_if_exists(f"remainder:{rid}:before_1_day")
    
    print(f"Scheduled remainder for {remainder.id}")
    return JSONResponse(
                status_code=201,
                content={
                "message":"success",
            })

def remove_job_if_exists(job_id:str):
    try:
        scheduler.remove_job(job_id)
    except JobLookupError:
        pass

@router.post("/internal/unschedule_reminder")
def unschedule_remainder(payload:ScheduleReminderRequest, db:Session = Depends(get_db)):
    remainder_id = payload.id
    remainder = db.query(Remainder).filter(Remainder.id == remainder_id).first()
    if not remainder:
        return JSONResponse(
                    status_code=201,
                    content={
                    "message":"Remainder not found",
                })
    rid = remainder.id
    remove_job_if_exists(f"remainder:{rid}:before_1_day")
    remove_job_if_exists(f"remainder:{rid}:before_2_hours")
    remove_job_if_exists(f"remainder:{rid}:at_time")
    print(f"Unscheduled {remainder.id}")
    return JSONResponse(
                status_code=201,
                content={
                "message":"success",
    })