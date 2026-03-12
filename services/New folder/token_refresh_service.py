import time
from typing import Optional
from loguru import logger
from models.account import Account
from database.repositories.account_repository import AccountRepository
from utils.generators import PerseusGenerator

class TokenRefreshService:
    def __init__(self, http_client=None, account_repo=None):
        self.http_client = http_client
        self.account_repo = account_repo or AccountRepository()
        self.TOKEN_URL = "https://talabat.dh-auth.io/api/v5/oauth2/token"

    def refresh_if_unauthorized(self, account: Account) -> Optional[Account]:
        """تحديث التوكن فقط عند انتهاء الصلاحية (401)"""
        if not account.refresh_token:
            logger.error(f"❌ No refresh token for {account.email}")
            return None

        logger.info(f"🔄 Refreshing expired token for {account.email}...")
        payload = {
            "client_id": "android",
            "client_secret": "cX0lBlki8tP7t3jT6SPiXZGWEI0Ozqyyiwc3qeUifdXeMu8nCJ",
            "grant_type": "refresh_token",
            "refresh_token": account.refresh_token
        }
        
        headers = {
            "Content-Type": "application/json",
            "User-Agent": account.user_agent ,
            "x-device-id": account.x_device_id
        }

        try:
            response = self.http_client.post(self.TOKEN_URL, json=payload, headers=headers)
            if response.status_code == 200:
                data = response.json()
                # تنظيف وتحديث البيانات
                account.access_token = data.get('access_token').replace('bearer ', '')
                account.refresh_token = data.get('refresh_token', account.refresh_token)
                
                # تحديث معرفات Perseus لتبدو كجلسة جديدة تماماً
                new_ids = PerseusGenerator.generate_perseus_headers()
                account.perseus_session_id = new_ids["perseus-session-id"]
                account.perseus_client_id = new_ids["perseus-client-id"]
                
                # حفظ التحديثات في جدول الحسابات الناجحة
                self.account_repo.update_account(account.id, {
                    "access_token": account.access_token,
                    "refresh_token": account.refresh_token,
                    "perseus_session_id": account.perseus_session_id,
                    "perseus_client_id": account.perseus_client_id,
                    "token_timestamp": int(time.time())
                }, table="successful_accounts_turbo")
                
                logger.success(f"✅ Session renewed for {account.email}")
                return account
        except Exception as e:
            logger.error(f"❌ Critical error during token refresh: {e}")
        return None