"""
Database connection management for Marvel Champions Research Platform.

Provides async database connections, session management, and connection pooling.
"""
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncSession,
    async_sessionmaker
)
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy import create_engine
from contextlib import contextmanager
from typing import Generator, Optional
from mcda.config.settings import get_settings
import logging

logger = logging.getLogger(__name__)


class DatabaseManager:
    """
    Database connection manager with both sync and async support.

    Provides connection pooling, session management, and database
    connectivity for the research platform.
    """

    def __init__(self):
        self.settings = get_settings()
        self._async_engine = None
        self._sync_engine = None
        self._async_session_factory = None
        self._sync_session_factory = None

    def get_async_engine(self):
        """Get or create async database engine."""
        if self._async_engine is None:
            database_url = self.settings.get_database_url(async_driver=True)
            self._async_engine = create_async_engine(
                database_url,
                pool_size=self.settings.database_pool_size,
                max_overflow=self.settings.database_max_overflow,
                echo=self.settings.database_echo,
                pool_pre_ping=True,  # Verify connections before using
            )
            logger.info(f"Created async database engine: {database_url}")
        return self._async_engine

    def get_sync_engine(self):
        """Get or create sync database engine."""
        if self._sync_engine is None:
            database_url = self.settings.get_database_url(async_driver=False)
            self._sync_engine = create_engine(
                database_url,
                pool_size=self.settings.database_pool_size,
                max_overflow=self.settings.database_max_overflow,
                echo=self.settings.database_echo,
                pool_pre_ping=True,
            )
            logger.info(f"Created sync database engine: {database_url}")
        return self._sync_engine

    def get_async_session_factory(self):
        """Get or create async session factory."""
        if self._async_session_factory is None:
            engine = self.get_async_engine()
            self._async_session_factory = async_sessionmaker(
                bind=engine,
                class_=AsyncSession,
                expire_on_commit=False,
                autocommit=False,
                autoflush=False,
            )
        return self._async_session_factory

    def get_sync_session_factory(self):
        """Get or create sync session factory."""
        if self._sync_session_factory is None:
            engine = self.get_sync_engine()
            self._sync_session_factory = sessionmaker(
                bind=engine,
                autocommit=False,
                autoflush=False,
            )
        return self._sync_session_factory

    @contextmanager
    def get_sync_session(self) -> Generator[Session, None, None]:
        """
        Context manager for sync database sessions.

        Usage:
            with db_manager.get_sync_session() as session:
                # use session
            # automatically closed/committed
        """
        session_factory = self.get_sync_session_factory()
        session = session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    async def get_async_session(self) -> AsyncSession:
        """
        Get async database session.

        Usage:
            async with db_manager.get_async_session() as session:
                # use session
            # automatically closed/committed
        """
        session_factory = self.get_async_session_factory()
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    async def close(self):
        """Close all database connections."""
        if self._async_engine:
            await self._async_engine.dispose()
            logger.info("Closed async database engine")
        if self._sync_engine:
            self._sync_engine.dispose()
            logger.info("Closed sync database engine")

    async def health_check(self) -> bool:
        """
        Check database connectivity.

        Returns:
            True if database is accessible, False otherwise
        """
        try:
            async with self.get_async_session() as session:
                await session.execute("SELECT 1")
            logger.info("Database health check passed")
            return True
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return False


# Global database manager instance
db_manager = DatabaseManager()


def get_db_manager() -> DatabaseManager:
    """Get the global database manager instance."""
    return db_manager


@contextmanager
def get_sync_db_session() -> Generator[Session, None, None]:
    """
    Convenience function for getting sync database sessions.

    Usage:
        with get_sync_db_session() as session:
            cards = session.execute(select(Card)).scalars().all()
    """
    return db_manager.get_sync_session()