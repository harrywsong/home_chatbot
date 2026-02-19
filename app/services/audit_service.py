"""Audit logging service for comprehensive system activity tracking."""
from datetime import datetime
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session
from uuid import UUID

from app.models.audit_log import AuditLog, AuditAction
from app.models.user import User


class AuditService:
    """Service for creating and managing audit log entries."""
    
    def __init__(self, db: Session):
        """Initialize the audit service.
        
        Args:
            db: Database session for audit log operations
        """
        self.db = db
    
    def audit_log(
        self,
        user_id: Optional[str],
        action: AuditAction,
        success: bool = True,
        resource_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ) -> AuditLog:
        """Create an audit log entry.
        
        This is the core function for creating audit log entries. All entries
        are immutable (append-only) and cannot be deleted by regular users.
        
        Args:
            user_id: UUID of the user performing the action (None for system actions)
            action: The type of action being logged
            success: Whether the action was successful (default: True)
            resource_id: Optional UUID of the resource being acted upon
            ip_address: Optional IP address of the user
            details: Optional dictionary with additional context
            
        Returns:
            Created AuditLog entry
            
        Validates: Requirements 10.8 (immutable entries)
        """
        # Create audit log entry
        audit_entry = AuditLog(
            timestamp=datetime.utcnow(),
            user_id=user_id,
            action=action,
            resource_id=resource_id,
            ip_address=ip_address,
            success=success,
            details=details or {}
        )
        
        # Add to database (append-only, no updates or deletes)
        self.db.add(audit_entry)
        self.db.commit()
        self.db.refresh(audit_entry)
        
        return audit_entry
    
    # Helper functions for each action type
    
    def log_login(
        self,
        user_id: str,
        username: str,
        ip_address: Optional[str] = None
    ) -> AuditLog:
        """Log a successful user login.
        
        Args:
            user_id: UUID of the user who logged in
            username: Username of the user
            ip_address: Optional IP address
            
        Returns:
            Created AuditLog entry
            
        Validates: Requirement 10.1
        """
        return self.audit_log(
            user_id=user_id,
            action=AuditAction.LOGIN,
            success=True,
            ip_address=ip_address,
            details={
                'username': username,
                'timestamp': datetime.utcnow().isoformat()
            }
        )
    
    def log_login_failed(
        self,
        username: str,
        ip_address: Optional[str] = None,
        reason: Optional[str] = None
    ) -> AuditLog:
        """Log a failed authentication attempt.
        
        Args:
            username: Attempted username
            ip_address: Optional IP address
            reason: Optional reason for failure
            
        Returns:
            Created AuditLog entry
            
        Validates: Requirement 10.7
        """
        return self.audit_log(
            user_id=None,  # No user_id for failed login
            action=AuditAction.LOGIN_FAILED,
            success=False,
            ip_address=ip_address,
            details={
                'username': username,
                'reason': reason or 'Invalid credentials',
                'timestamp': datetime.utcnow().isoformat()
            }
        )
    
    def log_logout(
        self,
        user_id: str,
        username: str,
        ip_address: Optional[str] = None
    ) -> AuditLog:
        """Log a user logout.
        
        Args:
            user_id: UUID of the user who logged out
            username: Username of the user
            ip_address: Optional IP address
            
        Returns:
            Created AuditLog entry
        """
        return self.audit_log(
            user_id=user_id,
            action=AuditAction.LOGOUT,
            success=True,
            ip_address=ip_address,
            details={
                'username': username,
                'timestamp': datetime.utcnow().isoformat()
            }
        )
    
    def log_upload(
        self,
        user_id: str,
        document_id: str,
        file_name: str,
        file_type: str,
        file_size: int,
        ip_address: Optional[str] = None
    ) -> AuditLog:
        """Log a document upload.
        
        Args:
            user_id: UUID of the user uploading the document
            document_id: UUID of the uploaded document
            file_name: Original filename
            file_type: Type of file (pdf, docx, etc.)
            file_size: Size of file in bytes
            ip_address: Optional IP address
            
        Returns:
            Created AuditLog entry
            
        Validates: Requirement 10.2
        """
        return self.audit_log(
            user_id=user_id,
            action=AuditAction.UPLOAD,
            success=True,
            resource_id=document_id,
            ip_address=ip_address,
            details={
                'document_id': document_id,
                'file_name': file_name,
                'file_type': file_type,
                'file_size': file_size,
                'timestamp': datetime.utcnow().isoformat()
            }
        )
    
    def log_query(
        self,
        user_id: str,
        query_text: str,
        response_text: str,
        document_ids: List[str],
        share_code_used: Optional[str] = None,
        confidence: Optional[float] = None,
        processing_time: Optional[float] = None,
        ip_address: Optional[str] = None
    ) -> AuditLog:
        """Log a RAG query.
        
        Args:
            user_id: UUID of the user submitting the query
            query_text: The query text
            response_text: The generated response
            document_ids: List of document IDs accessed
            share_code_used: Optional share code if used
            confidence: Optional confidence score
            processing_time: Optional processing time in seconds
            ip_address: Optional IP address
            
        Returns:
            Created AuditLog entry
            
        Validates: Requirement 10.3
        """
        return self.audit_log(
            user_id=user_id,
            action=AuditAction.QUERY,
            success=True,
            ip_address=ip_address,
            details={
                'query': query_text,
                'response': response_text,
                'document_ids': document_ids,
                'share_code_used': share_code_used,
                'confidence': confidence,
                'processing_time': processing_time,
                'timestamp': datetime.utcnow().isoformat()
            }
        )
    
    def log_share_code_generated(
        self,
        user_id: str,
        document_id: str,
        share_code: str,
        expires_at: datetime,
        ip_address: Optional[str] = None
    ) -> AuditLog:
        """Log share code generation.
        
        Args:
            user_id: UUID of the user generating the share code
            document_id: UUID of the document being shared
            share_code: The generated share code
            expires_at: Expiration datetime
            ip_address: Optional IP address
            
        Returns:
            Created AuditLog entry
            
        Validates: Requirement 10.4
        """
        return self.audit_log(
            user_id=user_id,
            action=AuditAction.SHARE_CODE_GENERATED,
            success=True,
            resource_id=document_id,
            ip_address=ip_address,
            details={
                'document_id': document_id,
                'share_code': share_code,
                'expires_at': expires_at.isoformat(),
                'timestamp': datetime.utcnow().isoformat()
            }
        )
    
    def log_share_code_used(
        self,
        user_id: str,
        share_code: str,
        document_id: str,
        owner_id: str,
        ip_address: Optional[str] = None
    ) -> AuditLog:
        """Log share code usage.
        
        Args:
            user_id: UUID of the user using the share code
            share_code: The share code used
            document_id: UUID of the document accessed
            owner_id: UUID of the document owner
            ip_address: Optional IP address
            
        Returns:
            Created AuditLog entry
            
        Validates: Requirement 10.5
        """
        return self.audit_log(
            user_id=user_id,
            action=AuditAction.SHARE_CODE_USED,
            success=True,
            resource_id=document_id,
            ip_address=ip_address,
            details={
                'share_code': share_code,
                'document_id': document_id,
                'owner_id': owner_id,
                'timestamp': datetime.utcnow().isoformat()
            }
        )
    
    def log_delete(
        self,
        user_id: str,
        document_id: str,
        file_name: Optional[str] = None,
        ip_address: Optional[str] = None
    ) -> AuditLog:
        """Log document deletion.
        
        Args:
            user_id: UUID of the user deleting the document
            document_id: UUID of the deleted document
            file_name: Optional filename
            ip_address: Optional IP address
            
        Returns:
            Created AuditLog entry
            
        Validates: Requirement 10.6
        """
        return self.audit_log(
            user_id=user_id,
            action=AuditAction.DELETE,
            success=True,
            resource_id=document_id,
            ip_address=ip_address,
            details={
                'document_id': document_id,
                'file_name': file_name,
                'timestamp': datetime.utcnow().isoformat()
            }
        )
    
    def log_share_code_revoked(
        self,
        user_id: str,
        share_code: str,
        document_id: str,
        ip_address: Optional[str] = None
    ) -> AuditLog:
        """Log share code revocation.
        
        Args:
            user_id: UUID of the user revoking the share code
            share_code: The revoked share code
            document_id: UUID of the document
            ip_address: Optional IP address
            
        Returns:
            Created AuditLog entry
        """
        return self.audit_log(
            user_id=user_id,
            action=AuditAction.SHARE_CODE_REVOKED,
            success=True,
            resource_id=document_id,
            ip_address=ip_address,
            details={
                'share_code': share_code,
                'document_id': document_id,
                'timestamp': datetime.utcnow().isoformat()
            }
        )
    
    def log_share_code_refresh(
        self,
        refreshed_count: int,
        deleted_count: int = 0
    ) -> AuditLog:
        """Log daily share code refresh operation.
        
        Args:
            refreshed_count: Number of codes refreshed
            deleted_count: Number of expired codes deleted
            
        Returns:
            Created AuditLog entry
        """
        return self.audit_log(
            user_id=None,  # System action
            action=AuditAction.SHARE_CODE_REFRESH,
            success=True,
            details={
                'refreshed_count': refreshed_count,
                'deleted_count': deleted_count,
                'timestamp': datetime.utcnow().isoformat()
            }
        )
