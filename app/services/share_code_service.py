"""Share code service for time-limited document sharing."""
import secrets
import string
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
import pytz

from app.models.share_code import ShareCode
from app.models.document import Document
from app.services.audit_service import AuditService
from app.config import settings


class ShareCodeError(Exception):
    """Exception raised for share code operation failures."""
    pass


class ShareCodeService:
    """Service for managing time-limited share codes."""
    
    def __init__(self, db: Session):
        """Initialize the share code service.
        
        Args:
            db: Database session for share code operations
        """
        self.db = db
    
    def _generate_secure_code(self, length: int = 12) -> str:
        """Generate a cryptographically secure alphanumeric code.
        
        Args:
            length: Length of the code (default: 12)
            
        Returns:
            Secure random alphanumeric string
            
        Validates: Requirement 8.1
        """
        # Use alphanumeric characters (uppercase, lowercase, digits)
        alphabet = string.ascii_letters + string.digits
        
        # Generate cryptographically secure random code
        code = ''.join(secrets.choice(alphabet) for _ in range(length))
        
        return code
    
    def _calculate_next_midnight_est(self, current_time: Optional[datetime] = None) -> datetime:
        """Calculate the next 12:00:00 AM EST from the current time.
        
        Args:
            current_time: Current time (default: now in UTC)
            
        Returns:
            DateTime representing next midnight EST
            
        Validates: Requirement 8.3
        """
        if current_time is None:
            current_time = datetime.utcnow()
        
        # Get EST timezone
        est_tz = pytz.timezone(settings.share_code_timezone)
        
        # Convert current time to EST
        if current_time.tzinfo is None:
            # Assume UTC if no timezone info
            utc_tz = pytz.UTC
            current_time = utc_tz.localize(current_time)
        
        current_est = current_time.astimezone(est_tz)
        
        # Calculate next midnight EST
        # If we're before midnight today, use today's midnight
        # If we're at or after midnight, use tomorrow's midnight
        next_midnight = current_est.replace(hour=0, minute=0, second=0, microsecond=0)
        
        # If current time is at or after midnight, add one day
        if current_est >= next_midnight:
            next_midnight = next_midnight + timedelta(days=1)
        
        # Convert back to UTC for storage
        next_midnight_utc = next_midnight.astimezone(pytz.UTC)
        
        # Return as naive datetime (UTC)
        return next_midnight_utc.replace(tzinfo=None)
    
    def generate_share_code(
        self,
        user_id: str,
        document_id: str
    ) -> Dict[str, Any]:
        """Generate a share code for a document.
        
        Args:
            user_id: UUID of the user creating the share code
            document_id: UUID of the document to share
            
        Returns:
            Dictionary containing:
                - code: The generated share code
                - document_id: The document ID
                - expires_at: Expiration datetime
                - created_by: User ID who created the code
                
        Raises:
            ShareCodeError: If user doesn't own document or generation fails
            
        Validates: Requirements 8.1, 8.2, 8.3
        """
        # Step 1: Verify ownership
        document = self.db.query(Document).filter(
            Document.document_id == document_id
        ).first()
        
        if not document:
            raise ShareCodeError("Document not found")
        
        if str(document.owner_id) != str(user_id):
            raise ShareCodeError("Permission denied: User does not own this document")
        
        # Step 2: Generate cryptographically secure code
        max_attempts = 10
        code = None
        
        for attempt in range(max_attempts):
            candidate_code = self._generate_secure_code(settings.share_code_length)
            
            # Step 3: Ensure uniqueness
            existing = self.db.query(ShareCode).filter(
                ShareCode.code == candidate_code
            ).first()
            
            if not existing:
                code = candidate_code
                break
        
        if code is None:
            raise ShareCodeError("Failed to generate unique share code after multiple attempts")
        
        # Step 4: Calculate expiration (12:00:00 AM EST next day)
        current_time = datetime.utcnow()
        expiry_time = self._calculate_next_midnight_est(current_time)
        
        # Step 5: Create share code entry
        share_code_entry = ShareCode(
            code=code,
            document_id=document_id,
            owner_id=user_id,
            created_at=current_time,
            expires_at=expiry_time,
            usage_count=0,
            last_used_by=None,
            last_used_at=None
        )
        
        try:
            self.db.add(share_code_entry)
            self.db.commit()
            self.db.refresh(share_code_entry)
        except IntegrityError as e:
            self.db.rollback()
            raise ShareCodeError(f"Failed to create share code: {str(e)}")
        
        # Step 6: Log share code generation
        audit_service = AuditService(self.db)
        audit_service.log_share_code_generated(
            user_id=str(user_id),
            document_id=str(document_id),
            share_code=code,
            expires_at=expiry_time
        )
        
        # Step 7: Return result
        return {
            'code': code,
            'document_id': str(document_id),
            'expires_at': expiry_time,
            'created_by': str(user_id)
        }

    def validate_share_code(
        self,
        code: str,
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Validate a share code and update usage tracking.
        
        Args:
            code: The share code to validate
            user_id: Optional user ID who is using the code (for tracking)
            
        Returns:
            Dictionary containing:
                - valid: Boolean indicating if code is valid
                - document_id: Document ID if valid (None otherwise)
                - owner_id: Owner ID if valid (None otherwise)
                - expires_at: Expiration time if valid (None otherwise)
                
        Validates: Requirements 8.4, 8.5
        """
        # Query the share code
        share_code = self.db.query(ShareCode).filter(
            ShareCode.code == code
        ).first()
        
        # Check if code exists
        if not share_code:
            return {
                'valid': False,
                'document_id': None,
                'owner_id': None,
                'expires_at': None
            }
        
        # Check if code has expired
        current_time = datetime.utcnow()
        if current_time >= share_code.expires_at:
            return {
                'valid': False,
                'document_id': None,
                'owner_id': None,
                'expires_at': None
            }
        
        # Code is valid - update usage tracking
        share_code.usage_count += 1
        share_code.last_used_at = current_time
        
        if user_id:
            share_code.last_used_by = user_id
        
        try:
            self.db.commit()
            self.db.refresh(share_code)
            
            # Log share code usage
            if user_id:
                audit_service = AuditService(self.db)
                audit_service.log_share_code_used(
                    user_id=str(user_id),
                    share_code=code,
                    document_id=str(share_code.document_id),
                    owner_id=str(share_code.owner_id)
                )
        except Exception as e:
            self.db.rollback()
            # Even if tracking update fails, we still return valid
            # since the code itself is valid
            pass
        
        # Return validation result with document access information
        return {
            'valid': True,
            'document_id': str(share_code.document_id),
            'owner_id': str(share_code.owner_id),
            'expires_at': share_code.expires_at
        }

    def revoke_share_code(
        self,
        user_id: str,
        code: str
    ) -> bool:
        """Revoke a share code.
        
        Args:
            user_id: UUID of the user requesting revocation
            code: The share code to revoke
            
        Returns:
            True if revocation successful, False otherwise
            
        Raises:
            ShareCodeError: If user doesn't own the document or code not found
            
        Validates: Requirement 8.6
        """
        # Query the share code
        share_code = self.db.query(ShareCode).filter(
            ShareCode.code == code
        ).first()
        
        if not share_code:
            raise ShareCodeError("Share code not found")
        
        # Verify user owns the document
        if str(share_code.owner_id) != str(user_id):
            raise ShareCodeError("Permission denied: User does not own this document")
        
        # Delete the share code from database
        try:
            # Store info before deletion for audit log
            doc_id = str(share_code.document_id)
            code_value = share_code.code
            
            self.db.delete(share_code)
            self.db.commit()
            
            # Log share code revocation
            audit_service = AuditService(self.db)
            audit_service.log_share_code_revoked(
                user_id=str(user_id),
                share_code=code_value,
                document_id=doc_id
            )
            
            return True
        except Exception as e:
            self.db.rollback()
            raise ShareCodeError(f"Failed to revoke share code: {str(e)}")

    def refresh_all_share_codes(self) -> Dict[str, Any]:
        """Refresh all active share codes with new values and expiration times.
        
        This function is designed to be called daily at 12:00:00 AM EST by the scheduler.
        It regenerates all active share codes with new random values, updates their
        expiration times to the next midnight EST, resets usage counters, and deletes
        expired codes.
        
        Returns:
            Dictionary containing:
                - refreshed_count: Number of codes refreshed
                - timestamp: Time of refresh operation
                
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        current_time = datetime.utcnow()
        
        # Step 1: Get all active share codes (WHERE expiresAt > currentTime)
        active_codes = self.db.query(ShareCode).filter(
            ShareCode.expires_at > current_time
        ).all()
        
        refreshed_count = 0
        next_expiry = self._calculate_next_midnight_est(current_time)
        
        # Step 2: Regenerate each code
        for old_code in active_codes:
            # Generate new unique code
            max_attempts = 10
            new_code = None
            
            for attempt in range(max_attempts):
                candidate_code = self._generate_secure_code(settings.share_code_length)
                
                # Ensure uniqueness (check against existing codes, excluding current one)
                existing = self.db.query(ShareCode).filter(
                    ShareCode.code == candidate_code
                ).first()
                
                if not existing:
                    new_code = candidate_code
                    break
            
            if new_code is None:
                # Skip this code if we can't generate a unique one
                continue
            
            # Step 3: Update the entry with new code, reset createdAt, set expiresAt, reset usageCount
            old_code.code = new_code
            old_code.created_at = current_time
            old_code.expires_at = next_expiry
            old_code.usage_count = 0
            old_code.last_used_by = None
            old_code.last_used_at = None
            
            refreshed_count += 1
        
        # Step 4: Delete all expired codes (WHERE expiresAt <= currentTime)
        expired_codes = self.db.query(ShareCode).filter(
            ShareCode.expires_at <= current_time
        ).all()
        
        deleted_count = len(expired_codes)
        
        for expired_code in expired_codes:
            self.db.delete(expired_code)
        
        # Commit all changes
        try:
            self.db.commit()
        except Exception as e:
            self.db.rollback()
            raise ShareCodeError(f"Failed to refresh share codes: {str(e)}")
        
        # Step 5: Log share code refresh
        audit_service = AuditService(self.db)
        audit_service.log_share_code_refresh(
            refreshed_count=refreshed_count,
            deleted_count=deleted_count
        )
        
        # Step 6: Return result
        return {
            'refreshed_count': refreshed_count,
            'timestamp': current_time
        }
