"""SQLAlchemy models and repository for job tracking.

Database schema:
- Batch: Stores import batch configuration snapshots
- Job: Individual product import jobs with status tracking
"""
import json
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session, relationship, sessionmaker

from .config import DB_PATH, logger
from .validators import JobStatus


class Base(DeclarativeBase):
    """SQLAlchemy declarative base."""
    pass


class Batch(Base):
    """Batch import configuration."""
    
    __tablename__ = "batches"
    
    batch_id = Column(String(64), primary_key=True)
    config_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationship
    jobs = relationship("Job", back_populates="batch", cascade="all, delete-orphan")
    
    def __repr__(self) -> str:
        return f"<Batch(batch_id={self.batch_id}, created_at={self.created_at})>"


class Job(Base):
    """Individual product import job."""
    
    __tablename__ = "jobs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    batch_id = Column(String(64), ForeignKey("batches.batch_id"), nullable=False, index=True)
    product_key = Column(String(255), nullable=False, index=True)
    source_hash = Column(String(32), nullable=False)
    files_json = Column(Text, nullable=False)
    parsed_title = Column(String(255), nullable=False)
    parsed_tokens_json = Column(Text, nullable=False)
    status = Column(String(20), default=JobStatus.QUEUED.value, nullable=False, index=True)
    attempts = Column(Integer, default=0, nullable=False)
    product_id = Column(Integer, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relationship
    batch = relationship("Batch", back_populates="jobs")
    
    def __repr__(self) -> str:
        return f"<Job(id={self.id}, product_key={self.product_key}, status={self.status})>"


# Database engine and session
engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def init_db() -> None:
    """Initialize database by creating all tables."""
    Base.metadata.create_all(bind=engine)
    logger.info(f"Database initialized at {DB_PATH}")


def get_session() -> Session:
    """Get a new database session.
    
    Returns:
        SQLAlchemy session.
    """
    return SessionLocal()


# Repository methods

def create_batch(config: dict[str, Any]) -> Batch:
    """Create a new batch.
    
    Args:
        config: Batch configuration dictionary.
        
    Returns:
        Created Batch instance.
    """
    from .utils import compute_hash
    
    # Generate batch ID from timestamp and config hash
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    config_hash = compute_hash(json.dumps(config, sort_keys=True))[:8]
    batch_id = f"batch_{timestamp}_{config_hash}"
    
    batch = Batch(
        batch_id=batch_id,
        config_json=json.dumps(config),
    )
    
    session = get_session()
    try:
        session.add(batch)
        session.commit()
        session.refresh(batch)
        logger.info(f"Created batch: {batch_id}")
        return batch
    except Exception as e:
        session.rollback()
        logger.error(f"Failed to create batch: {e}")
        raise
    finally:
        session.close()


def create_job(
    batch_id: str,
    product_key: str,
    source_hash: str,
    files: list[str],
    parsed_title: str,
    parsed_tokens: dict[str, Any],
) -> Job:
    """Create a new job.
    
    Args:
        batch_id: Parent batch ID.
        product_key: Product key (slug).
        source_hash: Source hash for idempotency.
        files: List of image file paths.
        parsed_title: Parsed product title.
        parsed_tokens: Parsed attribute tokens.
        
    Returns:
        Created Job instance.
    """
    job = Job(
        batch_id=batch_id,
        product_key=product_key,
        source_hash=source_hash,
        files_json=json.dumps(files),
        parsed_title=parsed_title,
        parsed_tokens_json=json.dumps(parsed_tokens),
        status=JobStatus.QUEUED.value,
    )
    
    session = get_session()
    try:
        session.add(job)
        session.commit()
        session.refresh(job)
        logger.info(f"Created job: {job.id} for product: {product_key}")
        return job
    except Exception as e:
        session.rollback()
        logger.error(f"Failed to create job for {product_key}: {e}")
        raise
    finally:
        session.close()


def get_next_job(batch_id: str, status: JobStatus = JobStatus.QUEUED) -> Job | None:
    """Get next job with specified status.
    
    Args:
        batch_id: Batch ID to filter by.
        status: Job status to filter by.
        
    Returns:
        Next job or None if no jobs available.
    """
    session = get_session()
    try:
        job = (
            session.query(Job)
            .filter(Job.batch_id == batch_id, Job.status == status.value)
            .order_by(Job.created_at)
            .first()
        )
        return job
    finally:
        session.close()


def mark_job_done(job_id: int, product_id: int) -> None:
    """Mark job as done.
    
    Args:
        job_id: Job ID.
        product_id: Created WooCommerce product ID.
    """
    session = get_session()
    try:
        job = session.query(Job).filter(Job.id == job_id).first()
        if job:
            job.status = JobStatus.DONE.value
            job.product_id = product_id
            job.updated_at = datetime.utcnow()
            session.commit()
            logger.info(f"Job {job_id} marked as done (product_id: {product_id})")
    except Exception as e:
        session.rollback()
        logger.error(f"Failed to mark job {job_id} as done: {e}")
        raise
    finally:
        session.close()


def mark_job_failed(job_id: int, error_message: str, increment_attempts: bool = True) -> None:
    """Mark job as failed.
    
    Args:
        job_id: Job ID.
        error_message: Error message.
        increment_attempts: Whether to increment attempt count.
    """
    session = get_session()
    try:
        job = session.query(Job).filter(Job.id == job_id).first()
        if job:
            job.status = JobStatus.FAILED.value
            job.error_message = error_message
            if increment_attempts:
                job.attempts += 1
            job.updated_at = datetime.utcnow()
            session.commit()
            logger.error(f"Job {job_id} marked as failed: {error_message}")
    except Exception as e:
        session.rollback()
        logger.error(f"Failed to mark job {job_id} as failed: {e}")
        raise
    finally:
        session.close()


def mark_job_processing(job_id: int) -> None:
    """Mark job as processing.
    
    Args:
        job_id: Job ID.
    """
    session = get_session()
    try:
        job = session.query(Job).filter(Job.id == job_id).first()
        if job:
            job.status = JobStatus.PROCESSING.value
            job.updated_at = datetime.utcnow()
            session.commit()
            logger.info(f"Job {job_id} marked as processing")
    except Exception as e:
        session.rollback()
        logger.error(f"Failed to mark job {job_id} as processing: {e}")
        raise
    finally:
        session.close()


def get_batch_stats(batch_id: str) -> dict[str, int]:
    """Get job statistics for a batch.
    
    Args:
        batch_id: Batch ID.
        
    Returns:
        Dictionary with counts by status.
    """
    session = get_session()
    try:
        jobs = session.query(Job).filter(Job.batch_id == batch_id).all()
        
        stats = {
            "total": len(jobs),
            JobStatus.QUEUED.value: 0,
            JobStatus.PROCESSING.value: 0,
            JobStatus.DONE.value: 0,
            JobStatus.FAILED.value: 0,
        }
        
        for job in jobs:
            if job.status in stats:
                stats[job.status] += 1
        
        return stats
    finally:
        session.close()


def get_failed_jobs(batch_id: str, max_attempts: int = 3) -> list[Job]:
    """Get failed jobs that can be retried.
    
    Args:
        batch_id: Batch ID.
        max_attempts: Maximum attempts allowed.
        
    Returns:
        List of failed jobs with attempts < max_attempts.
    """
    session = get_session()
    try:
        jobs = (
            session.query(Job)
            .filter(
                Job.batch_id == batch_id,
                Job.status == JobStatus.FAILED.value,
                Job.attempts < max_attempts,
            )
            .all()
        )
        return jobs
    finally:
        session.close()


def reset_job_status(job_id: int) -> None:
    """Reset job status to queued for retry.
    
    Args:
        job_id: Job ID.
    """
    session = get_session()
    try:
        job = session.query(Job).filter(Job.id == job_id).first()
        if job:
            job.status = JobStatus.QUEUED.value
            job.error_message = None
            job.updated_at = datetime.utcnow()
            session.commit()
            logger.info(f"Job {job_id} reset to queued for retry")
    except Exception as e:
        session.rollback()
        logger.error(f"Failed to reset job {job_id}: {e}")
        raise
    finally:
        session.close()


def get_all_jobs(batch_id: str) -> list[Job]:
    """Get all jobs for a batch.
    
    Args:
        batch_id: Batch ID.
        
    Returns:
        List of all jobs.
    """
    session = get_session()
    try:
        jobs = session.query(Job).filter(Job.batch_id == batch_id).order_by(Job.created_at).all()
        return jobs
    finally:
        session.close()
