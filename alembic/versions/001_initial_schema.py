"""Initial database schema

Revision ID: 001
Revises: 
Create Date: 2024-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from pgvector.sqlalchemy import Vector

# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Enable pgvector extension
    op.execute('CREATE EXTENSION IF NOT EXISTS vector')
    
    # Create users table
    op.create_table(
        'users',
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('username', sa.String(length=50), nullable=False),
        sa.Column('password_hash', sa.String(length=255), nullable=False),
        sa.Column('role', sa.Enum('REGULAR_USER', 'SUPERUSER', name='userrole'), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('last_login', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('user_id'),
        sa.UniqueConstraint('username')
    )
    op.create_index(op.f('ix_users_username'), 'users', ['username'], unique=False)
    
    # Create documents table
    op.create_table(
        'documents',
        sa.Column('document_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('owner_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('file_name', sa.String(length=255), nullable=False),
        sa.Column('file_type', sa.Enum('PDF', 'DOCX', 'XLSX', 'TXT', 'IMAGE', name='filetype'), nullable=False),
        sa.Column('upload_date', sa.DateTime(), nullable=False),
        sa.Column('size', sa.Integer(), nullable=False),
        sa.Column('status', sa.Enum('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED', name='processingstatus'), nullable=False),
        sa.Column('doc_metadata', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('chunks', postgresql.ARRAY(postgresql.UUID(as_uuid=True)), nullable=True),
        sa.Column('images', postgresql.ARRAY(postgresql.UUID(as_uuid=True)), nullable=True),
        sa.Column('error_message', sa.String(length=1000), nullable=True),
        sa.ForeignKeyConstraint(['owner_id'], ['users.user_id'], ),
        sa.PrimaryKeyConstraint('document_id')
    )
    op.create_index(op.f('ix_documents_owner_id'), 'documents', ['owner_id'], unique=False)
    
    # Create vector_chunks table
    op.create_table(
        'vector_chunks',
        sa.Column('chunk_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('document_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('owner_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('embedding', Vector(768), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('page_number', sa.Integer(), nullable=True),
        sa.Column('previous_chunk_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('next_chunk_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('image_references', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(['document_id'], ['documents.document_id'], ),
        sa.ForeignKeyConstraint(['owner_id'], ['users.user_id'], ),
        sa.PrimaryKeyConstraint('chunk_id')
    )
    op.create_index(op.f('ix_vector_chunks_document_id'), 'vector_chunks', ['document_id'], unique=False)
    op.create_index(op.f('ix_vector_chunks_owner_id'), 'vector_chunks', ['owner_id'], unique=False)
    
    # Create vector similarity search index (HNSW)
    op.execute(
        'CREATE INDEX vector_chunks_embedding_idx ON vector_chunks USING hnsw (embedding vector_cosine_ops)'
    )
    
    # Create images table
    op.create_table(
        'images',
        sa.Column('image_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('document_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('owner_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('image_data', sa.LargeBinary(), nullable=False),
        sa.Column('format', sa.String(length=10), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('ocr_text', sa.Text(), nullable=True),
        sa.Column('image_type', sa.String(length=20), nullable=True),
        sa.Column('structured_data', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('confidence', sa.String(length=10), nullable=True),
        sa.ForeignKeyConstraint(['document_id'], ['documents.document_id'], ),
        sa.ForeignKeyConstraint(['owner_id'], ['users.user_id'], ),
        sa.PrimaryKeyConstraint('image_id')
    )
    op.create_index(op.f('ix_images_document_id'), 'images', ['document_id'], unique=False)
    op.create_index(op.f('ix_images_owner_id'), 'images', ['owner_id'], unique=False)
    
    # Create share_codes table
    op.create_table(
        'share_codes',
        sa.Column('code', sa.String(length=12), nullable=False),
        sa.Column('document_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('owner_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('usage_count', sa.Integer(), nullable=False),
        sa.Column('last_used_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('last_used_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['document_id'], ['documents.document_id'], ),
        sa.ForeignKeyConstraint(['owner_id'], ['users.user_id'], ),
        sa.PrimaryKeyConstraint('code'),
        sa.UniqueConstraint('code')
    )
    op.create_index(op.f('ix_share_codes_code'), 'share_codes', ['code'], unique=False)
    op.create_index(op.f('ix_share_codes_document_id'), 'share_codes', ['document_id'], unique=False)
    op.create_index(op.f('ix_share_codes_owner_id'), 'share_codes', ['owner_id'], unique=False)
    op.create_index(op.f('ix_share_codes_expires_at'), 'share_codes', ['expires_at'], unique=False)
    
    # Create audit_logs table
    op.create_table(
        'audit_logs',
        sa.Column('entry_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('timestamp', sa.DateTime(), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('action', sa.Enum('LOGIN', 'LOGOUT', 'LOGIN_FAILED', 'UPLOAD', 'QUERY', 'DELETE', 
                                     'SHARE_CODE_GENERATED', 'SHARE_CODE_USED', 'SHARE_CODE_REVOKED',
                                     'SHARE_CODE_REFRESH', 'USER_CREATED', 'USER_DELETED', 
                                     name='auditaction'), nullable=False),
        sa.Column('resource_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('ip_address', sa.String(length=45), nullable=True),
        sa.Column('success', sa.Boolean(), nullable=False),
        sa.Column('details', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.PrimaryKeyConstraint('entry_id')
    )
    op.create_index(op.f('ix_audit_logs_timestamp'), 'audit_logs', ['timestamp'], unique=False)
    op.create_index(op.f('ix_audit_logs_user_id'), 'audit_logs', ['user_id'], unique=False)
    op.create_index(op.f('ix_audit_logs_action'), 'audit_logs', ['action'], unique=False)


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_index(op.f('ix_audit_logs_action'), table_name='audit_logs')
    op.drop_index(op.f('ix_audit_logs_user_id'), table_name='audit_logs')
    op.drop_index(op.f('ix_audit_logs_timestamp'), table_name='audit_logs')
    op.drop_table('audit_logs')
    
    op.drop_index(op.f('ix_share_codes_expires_at'), table_name='share_codes')
    op.drop_index(op.f('ix_share_codes_owner_id'), table_name='share_codes')
    op.drop_index(op.f('ix_share_codes_document_id'), table_name='share_codes')
    op.drop_index(op.f('ix_share_codes_code'), table_name='share_codes')
    op.drop_table('share_codes')
    
    op.drop_index(op.f('ix_images_owner_id'), table_name='images')
    op.drop_index(op.f('ix_images_document_id'), table_name='images')
    op.drop_table('images')
    
    op.execute('DROP INDEX IF EXISTS vector_chunks_embedding_idx')
    op.drop_index(op.f('ix_vector_chunks_owner_id'), table_name='vector_chunks')
    op.drop_index(op.f('ix_vector_chunks_document_id'), table_name='vector_chunks')
    op.drop_table('vector_chunks')
    
    op.drop_index(op.f('ix_documents_owner_id'), table_name='documents')
    op.drop_table('documents')
    
    op.drop_index(op.f('ix_users_username'), table_name='users')
    op.drop_table('users')
    
    # Drop enums
    op.execute('DROP TYPE IF EXISTS auditaction')
    op.execute('DROP TYPE IF EXISTS processingstatus')
    op.execute('DROP TYPE IF EXISTS filetype')
    op.execute('DROP TYPE IF EXISTS userrole')
    
    # Drop pgvector extension
    op.execute('DROP EXTENSION IF EXISTS vector')
