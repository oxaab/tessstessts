"""
قاعدة الـ repositories - مع تحسين عرض الأخطاء
"""

from typing import Optional, Dict, Any, List, TypeVar, Generic
from database.connection import db
from loguru import logger

T = TypeVar('T')

class BaseRepository(Generic[T]):
    """أساس لجميع الـ repositories"""
    
    def __init__(self, table_name: str):
        self.table_name = table_name
    
    def execute_query(self, query: str, params: tuple = None, fetch_one: bool = False) -> Optional[Any]:
        """تنفيذ استعلام مع إدارة الأخطاء"""
        try:
            with db.get_cursor(dictionary=True) as cursor:
                if params:
                    # تحويل أي list أو dict إلى JSON string
                    processed_params = []
                    for param in params:
                        if isinstance(param, (dict, list)):
                            import json
                            processed_params.append(json.dumps(param, ensure_ascii=False))
                        else:
                            processed_params.append(param)
                    
                    cursor.execute(query, tuple(processed_params))
                else:
                    cursor.execute(query)
                
                if query.strip().upper().startswith('SELECT'):
                    if fetch_one:
                        return cursor.fetchone()
                    return cursor.fetchall()
                else:
                    return cursor.lastrowid
                
        except Exception as e:
            logger.error(f"❌ Query execution failed: {e}")
            logger.error(f"Query: {query[:200]}...")
            if params:
                logger.error(f"Params types: {[type(p).__name__ for p in params]}")
                # عرض أول 100 حرف من كل parameter
                for i, p in enumerate(params):
                    if p and isinstance(p, str) and len(p) > 100:
                        logger.error(f"Param {i}: {p[:100]}...")
                    else:
                        logger.error(f"Param {i}: {p}")
            raise
    
    def insert(self, data: Dict[str, Any]) -> int:
        """إدراج سجل جديد"""
        columns = ', '.join(data.keys())
        placeholders = ', '.join(['%s'] * len(data))
        query = f"INSERT INTO {self.table_name} ({columns}) VALUES ({placeholders})"
        
        return self.execute_query(query, tuple(data.values()))
    
    def delete(self, id: int) -> bool:
        """حذف سجل بالمعرف"""
        query = f"DELETE FROM {self.table_name} WHERE id = %s"
        result = self.execute_query(query, (id,))
        return result is not None