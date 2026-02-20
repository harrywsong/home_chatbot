#!/usr/bin/env python3
"""
Complete database setup script for Privacy-Focused RAG Chatbot.

This script performs the following operations:
1. Creates the PostgreSQL database if it doesn't exist
2. Installs the pgvector extension
3. Runs all Alembic migrations to create tables and indexes
4. Creates an initial superuser account

Usage:
    python scripts/complete_setup.py [--username USERNAME] [--password PASSWORD]

Arguments:
    --username: Superuser username (default: admin)
    --password: Superuser password (default: admin123)
"""
import sys
import os
import argparse
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from alembic.config import Config
from alembic import command
import bcrypt
import uuid

from app.config import settings
from app.models.user import User, UserRole


def print_header(message: str):
    """Print a formatted header."""
    print()
    print("=" * 70)
    print(f"  {message}")
    print("=" * 70)
    print()


def print_step(step_num: int, message: str):
    """Print a formatted step message."""
    print(f"\n[Step {step_num}] {message}")
    print("-" * 70)


def create_database():
    """Create database if it doesn't exist."""
    # Parse database URL to get connection without database name
    db_url = settings.database_url
    db_name = db_url.split('/')[-1]
    base_url = db_url.rsplit('/', 1)[0]
    
    print(f"Database name: {db_name}")
    print(f"Connecting to PostgreSQL server...")
    
    # Connect to postgres database to create our database
    try:
        engine = create_engine(f"{base_url}/postgres", isolation_level="AUTOCOMMIT")
        
        with engine.connect() as conn:
            # Check if database exists
            result = conn.execute(
                text(f"SELECT 1 FROM pg_database WHERE datname = '{db_name}'")
            )
            
            if not result.fetchone():
                print(f"Creating database: {db_name}")
                conn.execute(text(f"CREATE DATABASE {db_name}"))
                print(f"✓ Database '{db_name}' created successfully!")
            else:
                print(f"✓ Database '{db_name}' already exists.")
        
        engine.dispose()
        return True
        
    except Exception as e:
        print(f"✗ Error creating database: {e}")
        return False


def enable_pgvector():
    """Enable pgvector extension."""
    print("Enabling pgvector extension...")
    
    try:
        engine = create_engine(settings.database_url, isolation_level="AUTOCOMMIT")
        
        with engine.connect() as conn:
            # Enable pgvector extension
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            
            # Verify extension is installed
            result = conn.execute(
                text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            )
            version = result.fetchone()
            
            if version:
                print(f"✓ pgvector extension enabled (version: {version[0]})")
            else:
                print("✗ Failed to verify pgvector extension")
                return False
        
        engine.dispose()
        return True
        
    except Exception as e:
        print(f"✗ Error enabling pgvector: {e}")
        print("\nNote: Make sure pgvector is installed on your PostgreSQL server.")
        print("Installation instructions: https://github.com/pgvector/pgvector")
        return False


def run_migrations():
    """Run all Alembic migrations."""
    print("Running database migrations...")
    
    try:
        # Get the alembic.ini path
        alembic_ini = Path(__file__).parent.parent / "alembic.ini"
        
        if not alembic_ini.exists():
            print(f"✗ alembic.ini not found at: {alembic_ini}")
            return False
        
        # Create Alembic config
        alembic_cfg = Config(str(alembic_ini))
        
        # Run migrations to head
        command.upgrade(alembic_cfg, "head")
        
        print("✓ All migrations completed successfully!")
        return True
        
    except Exception as e:
        print(f"✗ Error running migrations: {e}")
        return False


def create_superuser(username: str = "admin", password: str = "admin123"):
    """Create initial superuser account."""
    print(f"Creating superuser account: {username}")
    
    try:
        engine = create_engine(settings.database_url)
        SessionLocal = sessionmaker(bind=engine)
        db = SessionLocal()
        
        try:
            # Check if superuser already exists
            existing_user = db.query(User).filter(User.username == username).first()
            
            if existing_user:
                print(f"✓ Superuser '{username}' already exists.")
                print(f"  User ID: {existing_user.user_id}")
                print(f"  Role: {existing_user.role.value}")
                return True
            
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
            
            print(f"✓ Superuser '{username}' created successfully!")
            print(f"  User ID: {superuser.user_id}")
            print(f"  Username: {username}")
            print(f"  Password: {password}")
            print(f"  Role: {superuser.role.value}")
            print()
            print("  ⚠️  IMPORTANT: Change the default password after first login!")
            
            return True
            
        except Exception as e:
            db.rollback()
            print(f"✗ Error creating superuser: {e}")
            return False
        finally:
            db.close()
            engine.dispose()
            
    except Exception as e:
        print(f"✗ Error connecting to database: {e}")
        return False


def verify_setup():
    """Verify the database setup is complete."""
    print("Verifying database setup...")
    
    try:
        engine = create_engine(settings.database_url)
        
        with engine.connect() as conn:
            # Check pgvector extension
            result = conn.execute(
                text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
            )
            if not result.fetchone():
                print("✗ pgvector extension not found")
                return False
            
            # Check tables exist
            tables = ['users', 'documents', 'vector_chunks', 'images', 'share_codes', 'audit_logs']
            for table in tables:
                result = conn.execute(
                    text(f"SELECT 1 FROM information_schema.tables WHERE table_name = '{table}'")
                )
                if not result.fetchone():
                    print(f"✗ Table '{table}' not found")
                    return False
            
            # Check vector index exists
            result = conn.execute(
                text("SELECT 1 FROM pg_indexes WHERE indexname = 'vector_chunks_embedding_idx'")
            )
            if not result.fetchone():
                print("✗ Vector similarity index not found")
                return False
            
            print("✓ All database components verified successfully!")
            return True
        
        engine.dispose()
        
    except Exception as e:
        print(f"✗ Error verifying setup: {e}")
        return False


def print_next_steps():
    """Print next steps after successful setup."""
    print()
    print("=" * 70)
    print("  Setup Complete!")
    print("=" * 70)
    print()
    print("Next steps:")
    print()
    print("1. Start Ollama service:")
    print("   $ ollama serve")
    print()
    print("2. Pull required Ollama models:")
    print("   $ ollama pull nomic-embed-text    # For text embeddings")
    print("   $ ollama pull llama2              # For text generation")
    print("   $ ollama pull llava               # For image analysis")
    print()
    print("3. Configure environment variables (if not already done):")
    print("   - Copy .env.example to .env")
    print("   - Update DATABASE_URL, OLLAMA_BASE_URL, and SECRET_KEY")
    print()
    print("4. Start the application:")
    print("   $ uvicorn app.main:app --reload")
    print()
    print("5. Access the API:")
    print("   - API: http://localhost:8000")
    print("   - Docs: http://localhost:8000/docs")
    print("   - ReDoc: http://localhost:8000/redoc")
    print()
    print("6. Login with superuser credentials:")
    print("   - Use the username and password created above")
    print("   - Change the default password immediately!")
    print()
    print("=" * 70)
    print()


def main():
    """Main setup function."""
    # Parse command line arguments
    parser = argparse.ArgumentParser(
        description="Complete database setup for Privacy-Focused RAG Chatbot"
    )
    parser.add_argument(
        "--username",
        default="admin",
        help="Superuser username (default: admin)"
    )
    parser.add_argument(
        "--password",
        default="admin123",
        help="Superuser password (default: admin123)"
    )
    args = parser.parse_args()
    
    # Print header
    print_header("Privacy-Focused RAG Chatbot - Complete Database Setup")
    
    print("Configuration:")
    print(f"  Database URL: {settings.database_url}")
    print(f"  Superuser: {args.username}")
    print(f"  Bcrypt cost factor: {settings.bcrypt_cost_factor}")
    
    # Step 1: Create database
    print_step(1, "Creating Database")
    if not create_database():
        print("\n✗ Setup failed at step 1")
        sys.exit(1)
    
    # Step 2: Enable pgvector
    print_step(2, "Enabling pgvector Extension")
    if not enable_pgvector():
        print("\n✗ Setup failed at step 2")
        sys.exit(1)
    
    # Step 3: Run migrations
    print_step(3, "Running Database Migrations")
    if not run_migrations():
        print("\n✗ Setup failed at step 3")
        sys.exit(1)
    
    # Step 4: Create superuser
    print_step(4, "Creating Initial Superuser")
    if not create_superuser(args.username, args.password):
        print("\n✗ Setup failed at step 4")
        sys.exit(1)
    
    # Step 5: Verify setup
    print_step(5, "Verifying Setup")
    if not verify_setup():
        print("\n✗ Setup verification failed")
        sys.exit(1)
    
    # Print next steps
    print_next_steps()


if __name__ == "__main__":
    main()
