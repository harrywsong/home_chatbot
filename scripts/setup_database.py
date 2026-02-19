"""Database setup script for initial configuration."""
import sys
import os
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import create_engine, text
from app.config import settings
from app.database import Base
from app.models import User, Document, VectorChunk, Image, ShareCode, AuditLog
from app.models.user import UserRole
import bcrypt
import uuid


def create_database():
    """Create database if it doesn't exist."""
    # Parse database URL to get connection without database name
    db_url = settings.database_url
    db_name = db_url.split('/')[-1]
    base_url = db_url.rsplit('/', 1)[0]
    
    # Connect to postgres database to create our database
    engine = create_engine(f"{base_url}/postgres")
    
    with engine.connect() as conn:
        conn.execution_options(isolation_level="AUTOCOMMIT")
        
        # Check if database exists
        result = conn.execute(
            text(f"SELECT 1 FROM pg_database WHERE datname = '{db_name}'")
        )
        
        if not result.fetchone():
            print(f"Creating database: {db_name}")
            conn.execute(text(f"CREATE DATABASE {db_name}"))
            print(f"Database {db_name} created successfully!")
        else:
            print(f"Database {db_name} already exists.")
    
    engine.dispose()


def enable_pgvector():
    """Enable pgvector extension."""
    engine = create_engine(settings.database_url)
    
    with engine.connect() as conn:
        conn.execution_options(isolation_level="AUTOCOMMIT")
        print("Enabling pgvector extension...")
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        print("pgvector extension enabled!")
    
    engine.dispose()


def create_tables():
    """Create all database tables."""
    engine = create_engine(settings.database_url)
    
    print("Creating database tables...")
    Base.metadata.create_all(bind=engine)
    print("Database tables created successfully!")
    
    engine.dispose()


def create_superuser(username: str = "admin", password: str = "admin123"):
    """Create initial superuser account."""
    from sqlalchemy.orm import sessionmaker
    
    engine = create_engine(settings.database_url)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    
    try:
        # Check if superuser already exists
        existing_user = db.query(User).filter(User.username == username).first()
        
        if existing_user:
            print(f"Superuser '{username}' already exists.")
            return
        
        # Hash password
        password_hash = bcrypt.hashpw(
            password.encode('utf-8'),
            bcrypt.gensalt(rounds=settings.bcrypt_cost_factor)
        ).decode('utf-8')
        
        # Create superuser
        superuser = User(
            user_id=uuid.uuid4(),
            username=username,
            password_hash=password_hash,
            role=UserRole.SUPERUSER
        )
        
        db.add(superuser)
        db.commit()
        
        print(f"Superuser '{username}' created successfully!")
        print(f"Username: {username}")
        print(f"Password: {password}")
        print("\n⚠️  IMPORTANT: Change the default password after first login!")
        
    except Exception as e:
        db.rollback()
        print(f"Error creating superuser: {e}")
        raise
    finally:
        db.close()
        engine.dispose()


def main():
    """Main setup function."""
    print("=" * 60)
    print("Privacy-Focused RAG Chatbot - Database Setup")
    print("=" * 60)
    print()
    
    try:
        # Step 1: Create database
        print("Step 1: Creating database...")
        create_database()
        print()
        
        # Step 2: Enable pgvector
        print("Step 2: Enabling pgvector extension...")
        enable_pgvector()
        print()
        
        # Step 3: Create tables
        print("Step 3: Creating database tables...")
        create_tables()
        print()
        
        # Step 4: Create superuser
        print("Step 4: Creating initial superuser...")
        create_superuser()
        print()
        
        print("=" * 60)
        print("Database setup completed successfully!")
        print("=" * 60)
        print()
        print("Next steps:")
        print("1. Start Ollama service: ollama serve")
        print("2. Pull required models:")
        print("   - ollama pull nomic-embed-text")
        print("   - ollama pull llama2")
        print("   - ollama pull llava")
        print("3. Start the application: uvicorn app.main:app --reload")
        print()
        
    except Exception as e:
        print(f"\n❌ Error during setup: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
