"""
Account Repository - مع دعم التحديثات الكاملة ونقل الحسابات
"""

import json
import time
from typing import Optional, List, Dict, Any
from database.repositories.base_repository import BaseRepository
from models.account import Account
from config.constants import DatabaseTables
from loguru import logger


class AccountRepository(BaseRepository):
    """العمليات المتعلقة بالحسابات"""
    
    def __init__(self):
        super().__init__(DatabaseTables.ACCOUNTS)
    
    def get_untested_accounts(self, limit: int = 10) -> List[Account]:
        """جلب الحسابات غير المختبرة من accounts_turbo"""
        query = f"""
            SELECT * FROM {self.table_name} 
            WHERE voucher_response = %s 
            LIMIT %s
        """
        rows = self.execute_query(query, ("لم يتم التجربة بعد", limit))
        return [Account.from_db_row(row) for row in rows] if rows else []
    
    def get_successful_account(self) -> Optional[Account]:
        """جلب حساب ناجح واحد من successful_accounts_turbo"""
        query = f"SELECT * FROM {DatabaseTables.SUCCESSFUL_ACCOUNTS} LIMIT 1"
        row = self.execute_query(query, fetch_one=True)
        return Account.from_db_row(row) if row else None
    
    def save_new_account(self, account_data: Dict[str, Any]) -> int:
        """حفظ حساب جديد في accounts_turbo"""
        try:
            # قائمة بجميع الحقول الممكنة
            all_fields = [
                'email', 'password', 'phone_number', 'first_name', 'last_name',
                'brand', 'model', 'os_version', 
                'x_device_id', 'x_device_token',
                'perseus_session_id', 'perseus_client_id', 
                'braze_id', 'access_token', 'refresh_token',
                'expires_in', 'token_timestamp',
                'headers', 'user_agent', 'voucher_response',
                'customer_id', 'cookies', 'last_activity', 'perseus_updated_at'
            ]
            
            # بناء القوائم بناءً على البيانات الموجودة
            fields = []
            values = []
            
            for field in all_fields:
                if field in account_data and account_data[field] is not None:
                    fields.append(field)
                    values.append(account_data[field])
            
            # التأكد من وجود voucher_response
            if 'voucher_response' not in fields:
                fields.append('voucher_response')
                values.append('لم يتم التجربة بعد')
            
            placeholders = ', '.join(['%s'] * len(fields))
            fields_str = ', '.join(fields)
            
            query = f"""
                INSERT INTO {self.table_name} 
                ({fields_str})
                VALUES ({placeholders})
            """
            
            logger.debug(f"Inserting account: {account_data.get('email', 'unknown')}")
            
            return self.execute_query(query, tuple(values))
            
        except Exception as e:
            logger.error(f"Failed to save account: {e}")
            return 0
    
    def update_account(self, account_id: int, update_data: Dict[str, Any], table: str = None) -> bool:
        """
        تحديث بيانات حساب موجود
        
        Args:
            account_id: معرف الحساب
            update_data: البيانات المراد تحديثها
            table: اسم الجدول (إذا كان None، يستخدم الجدول الافتراضي)
        
        Returns:
            True إذا نجح التحديث
        """
        if not update_data:
            logger.warning("⚠️ No data to update")
            return True
        
        target_table = table or self.table_name
        
        try:
            # تحويل أي بيانات JSON
            processed_data = {}
            for key, value in update_data.items():
                if isinstance(value, (dict, list)):
                    processed_data[key] = json.dumps(value, ensure_ascii=False)
                elif value is not None:
                    processed_data[key] = value
            
            if not processed_data:
                logger.warning("⚠️ No valid data to update")
                return True
            
            # بناء جملة SET
            set_clause = ', '.join([f"{key} = %s" for key in processed_data.keys()])
            query = f"UPDATE {target_table} SET {set_clause} WHERE id = %s"
            
            # تحضير الباراميترات
            params = list(processed_data.values()) + [account_id]
            
            # تنفيذ الاستعلام
            result = self.execute_query(query, tuple(params))
            
            logger.debug(f"✅ Account {account_id} updated in {target_table} with {len(processed_data)} fields")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to update account {account_id} in {target_table}: {e}")
            return False
    
    def update_token(self, account_id: int, new_access_token: str, new_refresh_token: str = None) -> bool:
        """تحديث التوكن"""
        update_data = {
            "access_token": new_access_token,
            "token_timestamp": int(time.time())
        }
        if new_refresh_token:
            update_data["refresh_token"] = new_refresh_token
        
        return self.update_account(account_id, update_data)
    
    # ✅ الدالة المفقودة - mark_voucher_result
    def mark_voucher_result(self, account: Account, is_success: bool, response: str):
        """
        تحديد نتيجة فحص القسيمة
        - الناجح (is_success=True) → successful_accounts_turbo
        - الفاشل (is_success=False) → failed_accounts_turbo
        """
        target_table = DatabaseTables.SUCCESSFUL_ACCOUNTS if is_success else DatabaseTables.FAILED_ACCOUNTS
        
        logger.info(f"📦 Moving account {account.email} to {target_table} (Voucher {'✅ Valid' if is_success else '❌ Invalid'})")
        
        try:
            # تجهيز البيانات للنقل
            # تحويل headers إلى JSON إذا كان dict
            headers_value = account.headers
            if isinstance(headers_value, dict):
                headers_value = json.dumps(headers_value, ensure_ascii=False)
            elif headers_value is None:
                headers_value = "{}"
            
            # إدراج في الجدول الهدف
            insert_query = f"""
                INSERT INTO {target_table} 
                (email, password, phone_number, first_name, last_name, brand, model, os_version, 
                 x_device_id, x_device_token, perseus_session_id, perseus_client_id, 
                 braze_id, access_token, refresh_token, expires_in, token_timestamp,
                 headers, user_agent, voucher_response, customer_id, cookies,
                 last_activity, perseus_updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            
            params = (
                account.email, 
                account.password, 
                getattr(account, 'phone_number', None),
                getattr(account, 'first_name', None), 
                getattr(account, 'last_name', None),
                account.brand, 
                account.model, 
                account.os_version,
                account.x_device_id, 
                account.x_device_token,
                account.perseus_session_id, 
                account.perseus_client_id,
                account.braze_id, 
                account.access_token, 
                account.refresh_token,
                account.expires_in, 
                account.token_timestamp,
                headers_value, 
                account.user_agent, 
                response[:5000] if response else "",  # تقليل الطول
                getattr(account, 'customer_id', None),
                getattr(account, 'cookies', None),
                int(time.time()), 
                account.perseus_updated_at
            )
            
            self.execute_query(insert_query, params)
            logger.debug(f"✅ Account inserted into {target_table}")
            
            # حذف من الجدول الأصلي (accounts_turbo)
            if account.id:
                self.delete(account.id)
                logger.debug(f"✅ Account {account.id} deleted from {self.table_name}")
            
            logger.success(f"✅ Successfully moved {account.email} to {target_table}")
            
        except Exception as e:
            logger.error(f"❌ Failed to move account {account.email}: {e}")
            raise
    
    def delete(self, id: int) -> bool:
        """حذف سجل بالمعرف"""
        query = f"DELETE FROM {self.table_name} WHERE id = %s"
        result = self.execute_query(query, (id,))
        return result is not None