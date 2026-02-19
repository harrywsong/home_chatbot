"""Admin service for superuser system management and monitoring."""
from datetime import datetime
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from uuid import UUID
import uuid

from app.models.user import User, UserRole
from app.models.document import Document
from app.models.audit_log import AuditLog, AuditAction
from app.models.share_code import ShareCode
from app.models.chunk import VectorChunk
from app.models.image import Image
from app.services.auth_service import AuthService
from app.services.audit_service import AuditService


class AdminServiceError(Exception):
    """Exception raised for admin service errors."""
    pass


class PermissionDeniedError(AdminServiceError):
    """Exception raised when user lacks required permissions."""
    pass


class AdminService:
    """Service for superuser administrative operations."""
    
    def __init__(self, db: Session):
        """Initialize the admin service.
        
        Args:
            db: Database session for admin operations
        """
        self.db = db
        self.auth_service = AuthService(db)
        self.audit_service = AuditService(db)
    
    def _verify_superuser(self, user_id: str) -> User:
        """Verify that the user is a superuser.
        
        Args:
            user_id: UUID of the user to verify
            
        Returns:
            User object if user is a superuser
            
        Raises:
            PermissionDeniedError: If user is not a superuser
        """
        user = self.db.query(User).filter(User.user_id == user_id).first()
        
        if not user:
            raise PermissionDeniedError("User not found")
        
        if user.role != UserRole.SUPERUSER:
            raise PermissionDeniedError("This operation requires superuser privileges")
        
        return user
    
    # User Management Functions (Task 22.1)
    
    def get_all_users(self, requesting_user_id: str) -> List[Dict[str, Any]]:
        """Get all users in the system with document counts and last login times.
        
        Args:
            requesting_user_id: UUID of the user making the request
            
        Returns:
            List of user dictionaries with metadata
            
        Raises:
            PermissionDeniedError: If requesting user is not a superuser
            
        Validates: Requirements 3.2, 19.6
        """
        # Verify superuser permissions
        self._verify_superuser(requesting_user_id)
        
        # Query all users with document counts
        users = self.db.query(
            User,
            func.count(Document.document_id).label('document_count')
        ).outerjoin(
            Document, User.user_id == Document.owner_id
        ).group_by(User.user_id).all()
        
        # Format user data
        user_list = []
        for user, doc_count in users:
            user_list.append({
                'user_id': str(user.user_id),
                'username': user.username,
                'role': user.role.value,
                'created_at': user.created_at.isoformat() if user.created_at else None,
                'last_login': user.last_login.isoformat() if user.last_login else None,
                'document_count': doc_count
            })
        
        return user_list
    
    def create_user(
        self,
        requesting_user_id: str,
        username: str,
        password: str,
        role: UserRole = UserRole.REGULAR_USER
    ) -> Dict[str, Any]:
        """Create a new user with validation.
        
        Args:
            requesting_user_id: UUID of the superuser creating the user
            username: Username for the new user (3-50 chars, alphanumeric + underscore)
            password: Plain text password to be hashed
            role: User role (default: REGULAR_USER)
            
        Returns:
            Dictionary with created user information
            
        Raises:
            PermissionDeniedError: If requesting user is not a superuser
            AdminServiceError: If validation fails or username already exists
            
        Validates: Requirements 12.6, 19.1, 19.2, 19.4, 19.5
        """
        # Verify superuser permissions
        self._verify_superuser(requesting_user_id)
        
        # Validate username format (3-50 chars, alphanumeric + underscore)
        if not username or len(username) < 3 or len(username) > 50:
            raise AdminServiceError("Username must be 3-50 characters")
        
        if not all(c.isalnum() or c == '_' for c in username):
            raise AdminServiceError("Username must be alphanumeric with underscores only")
        
        # Check if username already exists
        existing_user = self.db.query(User).filter(User.username == username).first()
        if existing_user:
            raise AdminServiceError(f"Username '{username}' already exists")
        
        # Hash password
        password_hash = self.auth_service.hash_password(password)
        
        # Create user
        new_user = User(
            user_id=uuid.uuid4(),
            username=username,
            password_hash=password_hash,
            role=role,
            created_at=datetime.utcnow()
        )
        
        self.db.add(new_user)
        self.db.commit()
        self.db.refresh(new_user)
        
        # Audit log
        self.audit_service.audit_log(
            user_id=requesting_user_id,
            action=AuditAction.USER_CREATED,
            success=True,
            resource_id=str(new_user.user_id),
            details={
                'username': username,
                'role': role.value,
                'created_by': requesting_user_id
            }
        )
        
        return {
            'user_id': str(new_user.user_id),
            'username': new_user.username,
            'role': new_user.role.value,
            'created_at': new_user.created_at.isoformat()
        }
    
    def delete_user(
        self,
        requesting_user_id: str,
        user_id_to_delete: str
    ) -> Dict[str, Any]:
        """Delete a user with cascade deletion of all associated data.
        
        This removes:
        - User record
        - All documents owned by the user
        - All chunks associated with those documents
        - All images associated with those documents
        - All share codes for those documents
        
        Args:
            requesting_user_id: UUID of the superuser performing the deletion
            user_id_to_delete: UUID of the user to delete
            
        Returns:
            Dictionary with deletion statistics
            
        Raises:
            PermissionDeniedError: If requesting user is not a superuser
            AdminServiceError: If user to delete doesn't exist
            
        Validates: Requirements 3.2, 12.6, 19.1
        """
        # Verify superuser permissions
        self._verify_superuser(requesting_user_id)
        
        # Find user to delete
        user_to_delete = self.db.query(User).filter(
            User.user_id == user_id_to_delete
        ).first()
        
        if not user_to_delete:
            raise AdminServiceError(f"User with ID {user_id_to_delete} not found")
        
        # Prevent self-deletion
        if str(requesting_user_id) == str(user_id_to_delete):
            raise AdminServiceError("Cannot delete your own user account")
        
        # Count items to be deleted for statistics
        document_count = self.db.query(Document).filter(
            Document.owner_id == user_id_to_delete
        ).count()
        
        chunk_count = self.db.query(VectorChunk).filter(
            VectorChunk.owner_id == user_id_to_delete
        ).count()
        
        image_count = self.db.query(Image).filter(
            Image.owner_id == user_id_to_delete
        ).count()
        
        share_code_count = self.db.query(ShareCode).filter(
            ShareCode.owner_id == user_id_to_delete
        ).count()
        
        username = user_to_delete.username
        
        # Delete user (cascade will handle related records due to ForeignKey ondelete="CASCADE")
        self.db.delete(user_to_delete)
        self.db.commit()
        
        # Audit log
        self.audit_service.audit_log(
            user_id=requesting_user_id,
            action=AuditAction.USER_DELETED,
            success=True,
            resource_id=user_id_to_delete,
            details={
                'username': username,
                'deleted_by': requesting_user_id,
                'documents_deleted': document_count,
                'chunks_deleted': chunk_count,
                'images_deleted': image_count,
                'share_codes_deleted': share_code_count
            }
        )
        
        return {
            'user_id': user_id_to_delete,
            'username': username,
            'documents_deleted': document_count,
            'chunks_deleted': chunk_count,
            'images_deleted': image_count,
            'share_codes_deleted': share_code_count
        }
    
    # Document Management Functions
    
    def get_all_documents(self, requesting_user_id: str) -> List[Dict[str, Any]]:
        """Get all documents across all users.
        
        Args:
            requesting_user_id: UUID of the superuser requesting documents
            
        Returns:
            List of document dictionaries with owner information
            
        Raises:
            PermissionDeniedError: If requesting user is not a superuser
            
        Validates: Requirement 3.1
        """
        # Verify superuser permissions
        self._verify_superuser(requesting_user_id)
        
        # Query all documents with owner information
        documents = self.db.query(Document, User).join(
            User, Document.owner_id == User.user_id
        ).all()
        
        # Format document data
        document_list = []
        for doc, owner in documents:
            document_list.append({
                'document_id': str(doc.document_id),
                'owner_id': str(doc.owner_id),
                'owner_username': owner.username,
                'file_name': doc.file_name,
                'file_type': doc.file_type.value,
                'upload_date': doc.upload_date.isoformat(),
                'size': doc.size,
                'status': doc.status.value,
                'chunk_count': len(doc.chunks) if doc.chunks else 0
            })
        
        return document_list
    
    # System Statistics Functions (Task 22.2)
    
    def get_system_stats(self, requesting_user_id: str) -> Dict[str, Any]:
        """Get real-time system statistics.
        
        Calculates:
        - Total users
        - Total documents
        - Total queries (from audit logs)
        - Total storage used (sum of document sizes)
        - Active share codes (non-expired)
        
        Args:
            requesting_user_id: UUID of the superuser requesting stats
            
        Returns:
            Dictionary with system statistics
            
        Raises:
            PermissionDeniedError: If requesting user is not a superuser
            
        Validates: Requirements 20.1, 20.2, 20.3, 20.4, 20.5, 20.6
        """
        # Verify superuser permissions
        self._verify_superuser(requesting_user_id)
        
        # Calculate statistics in real-time from database
        total_users = self.db.query(func.count(User.user_id)).scalar()
        
        total_documents = self.db.query(func.count(Document.document_id)).scalar()
        
        total_queries = self.db.query(func.count(AuditLog.entry_id)).filter(
            AuditLog.action == AuditAction.QUERY
        ).scalar()
        
        # Calculate total storage (sum of document sizes in bytes)
        storage_used = self.db.query(func.sum(Document.size)).scalar() or 0
        
        # Count active share codes (not expired)
        active_share_codes = self.db.query(func.count(ShareCode.code)).filter(
            ShareCode.expires_at > datetime.utcnow()
        ).scalar()
        
        return {
            'total_users': total_users,
            'total_documents': total_documents,
            'total_queries': total_queries,
            'storage_used_bytes': storage_used,
            'active_share_codes': active_share_codes,
            'timestamp': datetime.utcnow().isoformat()
        }
    
    # User Activity Monitoring (Task 22.3)
    
    def view_user_activity(
        self,
        requesting_user_id: str,
        target_user_id: str,
        limit: int = 50
    ) -> Dict[str, Any]:
        """View a specific user's activity including queries, uploads, and share codes.
        
        Args:
            requesting_user_id: UUID of the superuser requesting activity
            target_user_id: UUID of the user whose activity to view
            limit: Maximum number of recent items to return (default: 50)
            
        Returns:
            Dictionary with user activity data
            
        Raises:
            PermissionDeniedError: If requesting user is not a superuser
            AdminServiceError: If target user doesn't exist
            
        Validates: Requirement 3.5
        """
        # Verify superuser permissions
        self._verify_superuser(requesting_user_id)
        
        # Verify target user exists
        target_user = self.db.query(User).filter(
            User.user_id == target_user_id
        ).first()
        
        if not target_user:
            raise AdminServiceError(f"User with ID {target_user_id} not found")
        
        # Get recent queries
        query_logs = self.db.query(AuditLog).filter(
            AuditLog.user_id == target_user_id,
            AuditLog.action == AuditAction.QUERY
        ).order_by(desc(AuditLog.timestamp)).limit(limit).all()
        
        recent_queries = []
        for log in query_logs:
            recent_queries.append({
                'timestamp': log.timestamp.isoformat(),
                'question': log.details.get('query', '') if log.details else '',
                'answer': log.details.get('response', '') if log.details else '',
                'documents_accessed': log.details.get('document_ids', []) if log.details else []
            })
        
        # Get recent uploads
        recent_uploads = self.db.query(Document).filter(
            Document.owner_id == target_user_id
        ).order_by(desc(Document.upload_date)).limit(limit).all()
        
        upload_list = []
        for doc in recent_uploads:
            upload_list.append({
                'document_id': str(doc.document_id),
                'file_name': doc.file_name,
                'file_type': doc.file_type.value,
                'upload_date': doc.upload_date.isoformat(),
                'size': doc.size,
                'status': doc.status.value
            })
        
        # Get active share codes
        active_codes = self.db.query(ShareCode).filter(
            ShareCode.owner_id == target_user_id,
            ShareCode.expires_at > datetime.utcnow()
        ).all()
        
        share_code_list = []
        for code in active_codes:
            # Get document name
            document = self.db.query(Document).filter(
                Document.document_id == code.document_id
            ).first()
            
            share_code_list.append({
                'code': code.code,
                'document_id': str(code.document_id),
                'document_name': document.file_name if document else 'Unknown',
                'created_at': code.created_at.isoformat(),
                'expires_at': code.expires_at.isoformat(),
                'usage_count': code.usage_count
            })
        
        return {
            'user_id': str(target_user.user_id),
            'username': target_user.username,
            'recent_queries': recent_queries,
            'recent_uploads': upload_list,
            'active_share_codes': share_code_list
        }
    
    # Audit Log Access (Task 22.4)
    
    def get_audit_logs(
        self,
        requesting_user_id: str,
        user_id: Optional[str] = None,
        action: Optional[AuditAction] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get audit logs with optional filtering.
        
        Args:
            requesting_user_id: UUID of the superuser requesting logs
            user_id: Optional filter by user ID
            action: Optional filter by action type
            start_date: Optional filter by start date
            end_date: Optional filter by end date
            limit: Maximum number of logs to return (default: 100)
            
        Returns:
            List of audit log entries
            
        Raises:
            PermissionDeniedError: If requesting user is not a superuser
            
        Validates: Requirement 3.3
        """
        # Verify superuser permissions
        self._verify_superuser(requesting_user_id)
        
        # Build query with filters
        query = self.db.query(AuditLog)
        
        if user_id:
            query = query.filter(AuditLog.user_id == user_id)
        
        if action:
            query = query.filter(AuditLog.action == action)
        
        if start_date:
            query = query.filter(AuditLog.timestamp >= start_date)
        
        if end_date:
            query = query.filter(AuditLog.timestamp <= end_date)
        
        # Order by timestamp descending (most recent first)
        query = query.order_by(desc(AuditLog.timestamp)).limit(limit)
        
        # Execute query
        logs = query.all()
        
        # Format results
        log_list = []
        for log in logs:
            # Get username if user_id exists
            username = None
            if log.user_id:
                user = self.db.query(User).filter(User.user_id == log.user_id).first()
                username = user.username if user else 'Unknown'
            
            log_list.append({
                'entry_id': str(log.entry_id),
                'timestamp': log.timestamp.isoformat(),
                'user_id': str(log.user_id) if log.user_id else None,
                'username': username,
                'action': log.action.value,
                'resource_id': str(log.resource_id) if log.resource_id else None,
                'ip_address': log.ip_address,
                'success': log.success,
                'details': log.details
            })
        
        return log_list
