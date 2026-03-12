"""
Order Repository - معالجة الطلبات
"""

import json
from typing import Optional, Dict, Any
from database.repositories.base_repository import BaseRepository
from models.account import Account
from config.constants import DatabaseTables
from loguru import logger

class OrderRepository(BaseRepository):
    """العمليات المتعلقة بالطلبات"""
    
    def __init__(self):
        super().__init__(DatabaseTables.COMPLETED_ORDERS)
    
    def finalize_order(self, account: Account, status_code: int, response: str):
        """إنهاء الطلب ونقله للجدول المناسب"""
        
        # تحديد الجدول المناسب
        if status_code in [200, 201, 204]:
            target_table = DatabaseTables.COMPLETED_ORDERS
            logger.success(f"✅ Order completed for {account.email}")
        else:
            target_table = DatabaseTables.FAILED_ORDERS
            logger.error(f"❌ Order failed for {account.email} with status {status_code}")
        
        # تحضير البيانات
        # headers يجب أن يكون JSON صالح
        headers_data = {}
        if account.headers:
            if isinstance(account.headers, str):
                try:
                    # محاولة تحويل النص إلى JSON
                    headers_data = json.loads(account.headers)
                except:
                    # إذا فشل، نخزن النص كـ JSON string
                    headers_data = {"raw_headers": account.headers}
            elif isinstance(account.headers, dict):
                headers_data = account.headers
            else:
                headers_data = {"headers": str(account.headers)}
        
        # تحويل headers إلى JSON string صالح
        headers_json = json.dumps(headers_data, ensure_ascii=False)
        
        # تحضير query
        insert_query = f"""
            INSERT INTO {target_table} 
            (email, password, brand, model, os_version, x_device_id, 
             perseus_session_id, perseus_client_id, braze_id, access_token, 
             headers, voucher_response, order_status_code, final_order_response)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        params = (
            account.email,
            account.password,
            account.brand,
            account.model,
            account.os_version,
            account.x_device_id,
            account.perseus_session_id,
            account.perseus_client_id,
            account.braze_id,
            account.access_token,
            headers_json,  # JSON string صالح
            account.voucher_response ,
            status_code,
            response[:5000] if response else ""  # تقليل الطول
        )
        
        try:
            # إدراج في الجدول الجديد
            self.execute_query(insert_query, params)
            
            # حذف من جدول الناجحين
            delete_query = f"DELETE FROM {DatabaseTables.SUCCESSFUL_ACCOUNTS} WHERE id = %s"
            self.execute_query(delete_query, (account.id,))
            
            logger.info(f"✅ Order finalized for {account.email} -> {target_table}")
            
        except Exception as e:
            logger.error(f"❌ Failed to finalize order: {e}")
            raise