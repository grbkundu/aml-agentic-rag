#!/usr/bin/env python3
"""
Project Initialization Helper
Performs one-time setup tasks for local development
"""
import sys
import subprocess
from pathlib import Path
import logging
import time

PROJECT_ROOT = Path(__file__).resolve().parent.parent

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


def check_python_version():
    """Check Python version is 3.11+"""
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 11):
        logger.error(f"Python 3.11+ required, you have {version.major}.{version.minor}")
        return False
    logger.info(f"✓ Python {version.major}.{version.minor} detected")
    return True


def check_docker():
    """Check if Docker and Docker Compose are installed"""
    try:
        subprocess.run(['docker', '--version'], capture_output=True, check=True)
        logger.info("✓ Docker installed")
    except (subprocess.CalledProcessError, FileNotFoundError):
        logger.warning("✗ Docker not found. You can still use PostgreSQL if it's running separately.")
        return False
    
    try:
        subprocess.run(['docker-compose', '--version'], capture_output=True, check=True)
        logger.info("✓ Docker Compose installed")
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        logger.warning("✗ Docker Compose not found.")
        return False


def create_env_file():
    """Create .env file from template"""
    env_file = PROJECT_ROOT / '.env'
    env_example = PROJECT_ROOT / '.env.example'
    
    if env_file.exists():
        logger.info("✓ .env file already exists")
        return True
    
    if not env_example.exists():
        logger.error(".env.example not found")
        return False
    
    try:
        with open(env_example, 'r') as src:
            with open(env_file, 'w') as dst:
                dst.write(src.read())
        logger.info("✓ Created .env from template")
        logger.warning("  Please edit .env and add your API keys!")
        return True
    except Exception as e:
        logger.error(f"Failed to create .env: {str(e)}")
        return False


def start_postgres():
    """Start PostgreSQL with Docker Compose"""
    try:
        logger.info("Starting PostgreSQL container...")
        result = subprocess.run(
            ['docker-compose', 'up', '-d'],
            capture_output=True,
            text=True,
            cwd=PROJECT_ROOT,
        )
        if result.returncode == 0:
            logger.info("✓ PostgreSQL container started")
            logger.info("  Waiting for database to be ready...")
            time.sleep(5)
            return True
        else:
            logger.error(f"Failed to start PostgreSQL: {result.stderr}")
            return False
    except Exception as e:
        logger.error(f"Docker Compose error: {str(e)}")
        return False


def init_database():
    """Initialize database schema"""
    try:
        logger.info("Initializing database schema...")
        result = subprocess.run(
            [sys.executable, str(PROJECT_ROOT / 'main.py'), '--init-db'],
            capture_output=True,
            text=True,
            cwd=PROJECT_ROOT,
        )
        if result.returncode == 0:
            logger.info("✓ Database schema initialized")
            return True
        else:
            logger.error(f"Failed to initialize database: {result.stderr}")
            return False
    except Exception as e:
        logger.error(f"Database initialization error: {str(e)}")
        return False


def main():
    """Run all initialization steps"""
    logger.info("=" * 60)
    logger.info("AML Agentic RAG - Project Initialization")
    logger.info("=" * 60)
    
    steps = [
        ("Python version check", check_python_version),
        ("Docker check", check_docker),
        ("Create .env file", create_env_file),
        ("Start PostgreSQL", start_postgres),
        ("Initialize database", init_database),
    ]
    
    results = []
    for step_name, step_func in steps:
        logger.info(f"\n>>> {step_name}...")
        try:
            success = step_func()
            results.append((step_name, success))
        except Exception as e:
            logger.error(f"Error in {step_name}: {str(e)}")
            results.append((step_name, False))
    
    # Summary
    logger.info("\n" + "=" * 60)
    logger.info("Initialization Summary")
    logger.info("=" * 60)
    
    all_passed = True
    for step_name, success in results:
        status = "✓ PASS" if success else "✗ FAIL"
        logger.info(f"{status}: {step_name}")
        if not success:
            all_passed = False
    
    logger.info("=" * 60)
    
    if all_passed:
        logger.info("\n✓ Project initialization completed successfully!")
        logger.info("\nNext steps:")
        logger.info("1. Edit .env and add your LLM API keys")
        logger.info("2. Run: python main.py --health-check")
        logger.info("3. See README.md for usage instructions")
        return 0
    else:
        logger.error("\n✗ Some initialization steps failed. See above for details.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
