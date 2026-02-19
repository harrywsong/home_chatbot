"""Background scheduler for periodic tasks."""
import logging
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.services.share_code_service import ShareCodeService
from app.models.audit_log import AuditLog, AuditAction
from app.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global scheduler instance
scheduler = None


def refresh_share_codes_job():
    """Job function to refresh all share codes.
    
    This function is called by the scheduler at 12:00:00 AM EST daily.
    It creates a database session, calls the refresh function, logs the result,
    and creates an audit log entry.
    
    Validates: Requirements 9.1, 9.6
    """
    db: Session = SessionLocal()
    
    try:
        logger.info("Starting share code refresh job...")
        
        # Create share code service instance
        share_code_service = ShareCodeService(db)
        
        # Execute refresh
        result = share_code_service.refresh_all_share_codes()
        
        # Log completion with count
        logger.info(
            f"Share code refresh completed. Refreshed {result['refreshed_count']} codes at {result['timestamp']}"
        )
        
        # Create audit log entry
        audit_entry = AuditLog(
            timestamp=result['timestamp'],
            user_id=None,  # System action
            action=AuditAction.SHARE_CODE_REFRESH,
            resource_id=None,
            success=True,
            details={
                'refreshed_count': result['refreshed_count'],
                'timestamp': result['timestamp'].isoformat()
            }
        )
        
        db.add(audit_entry)
        db.commit()
        
        logger.info("Share code refresh audit log created successfully")
        
    except Exception as e:
        logger.error(f"Share code refresh job failed: {str(e)}")
        db.rollback()
        
        # Create audit log entry for failure
        try:
            audit_entry = AuditLog(
                timestamp=datetime.utcnow(),
                user_id=None,
                action=AuditAction.SHARE_CODE_REFRESH,
                resource_id=None,
                success=False,
                details={
                    'error': str(e)
                }
            )
            db.add(audit_entry)
            db.commit()
        except Exception as audit_error:
            logger.error(f"Failed to create audit log for failed refresh: {str(audit_error)}")
    
    finally:
        db.close()


def start_scheduler():
    """Start the background scheduler for periodic tasks.
    
    Sets up APScheduler with a cron trigger to run the share code refresh
    at 12:00:00 AM EST daily.
    
    Validates: Requirements 9.1, 9.6
    """
    global scheduler
    
    if scheduler is not None:
        logger.warning("Scheduler already started")
        return
    
    # Create scheduler instance
    scheduler = BackgroundScheduler(timezone=settings.share_code_timezone)
    
    # Parse refresh time from config (format: "HH:MM:SS")
    refresh_time_parts = settings.share_code_refresh_time.split(":")
    hour = int(refresh_time_parts[0])
    minute = int(refresh_time_parts[1])
    second = int(refresh_time_parts[2]) if len(refresh_time_parts) > 2 else 0
    
    # Schedule share code refresh at 12:00:00 AM EST daily
    scheduler.add_job(
        refresh_share_codes_job,
        trigger=CronTrigger(
            hour=hour,
            minute=minute,
            second=second,
            timezone=settings.share_code_timezone
        ),
        id='refresh_share_codes',
        name='Refresh Share Codes Daily',
        replace_existing=True
    )
    
    # Start the scheduler
    scheduler.start()
    
    logger.info(
        f"Scheduler started. Share code refresh scheduled for {hour:02d}:{minute:02d}:{second:02d} "
        f"{settings.share_code_timezone} daily"
    )


def stop_scheduler():
    """Stop the background scheduler.
    
    Gracefully shuts down the scheduler and waits for running jobs to complete.
    """
    global scheduler
    
    if scheduler is None:
        logger.warning("Scheduler not running")
        return
    
    scheduler.shutdown(wait=True)
    scheduler = None
    
    logger.info("Scheduler stopped")


def get_scheduler_status():
    """Get the current status of the scheduler.
    
    Returns:
        Dictionary containing scheduler status information
    """
    global scheduler
    
    if scheduler is None:
        return {
            'running': False,
            'jobs': []
        }
    
    jobs = []
    for job in scheduler.get_jobs():
        jobs.append({
            'id': job.id,
            'name': job.name,
            'next_run_time': job.next_run_time.isoformat() if job.next_run_time else None
        })
    
    return {
        'running': True,
        'jobs': jobs
    }
