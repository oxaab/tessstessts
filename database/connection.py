import mysql.connector
from mysql.connector import Error, pooling
from contextlib import contextmanager
from typing import Optional, Dict, Any, List
from loguru import logger
from config.settings import settings

class DatabaseConnection:
    """إدارة اتصال قاعدة البيانات باستخدام connection pool"""
    
    _instance = None
    _pool = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialize_pool()
        return cls._instance
    
    def _initialize_pool(self):
        """تهيئة pool الاتصالات"""
        try:
            self._pool = mysql.connector.pooling.MySQLConnectionPool(
                pool_name="talabat_pool",
                pool_size=5,
                pool_reset_session=True,
                host=settings.DB_HOST,
                database=settings.DB_NAME,
                user=settings.DB_USER,
                password=settings.DB_PASSWORD,
                port=settings.DB_PORT,
                autocommit=False
            )
            logger.info("✅ Database connection pool initialized")
        except Error as e:
            logger.error(f"❌ Failed to initialize connection pool: {e}")
            raise
    
    @contextmanager
    def get_connection(self):
        """الحصول على اتصال من pool"""
        conn = None
        try:
            conn = self._pool.get_connection()
            yield conn
        except Error as e:
            logger.error(f"❌ Error getting connection from pool: {e}")
            raise
        finally:
            if conn:
                conn.close()
    
    @contextmanager
    def get_cursor(self, dictionary: bool = True):
        """الحصول على cursor مع connection"""
        with self.get_connection() as conn:
            cursor = conn.cursor(dictionary=dictionary)
            try:
                yield cursor
                conn.commit()
            except Exception as e:
                conn.rollback()
                logger.error(f"❌ Database error: {e}")
                raise
            finally:
                cursor.close()

db = DatabaseConnection()