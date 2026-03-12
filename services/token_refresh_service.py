"""
خدمة تحديث التوكنات وإدارة الجلسات - مع شروط التحديث المحددة
"""

import time
import json
import requests
from typing import Optional, Dict, Any, Tuple
from loguru import logger

from models.account import Account
from clients.http_client import HTTPClient
from database.repositories.account_repository import AccountRepository
from utils.generators import PerseusGenerator
from exceptions.custom_exceptions import TokenRefreshError


class TokenRefreshService:
    """
    خدمة تحديث التوكنات وإدارة الجلسات
    - تحديث access_token كل 8 ساعات
    - تحديث Perseus IDs كل 30 دقيقة
    - حفظ التغييرات في قاعدة البيانات
    """
    
    # ثوابت التوقيت
    TOKEN_REFRESH_HOURS = 8
    TOKEN_REFRESH_SECONDS = 8 * 60 * 60  # 28800 ثانية
    PERSEUS_REFRESH_MINUTES = 30
    PERSEUS_REFRESH_SECONDS = 30 * 60  # 1800 ثانية
    
    def __init__(
        self,
        http_client: HTTPClient = None,
        account_repo: AccountRepository = None
    ):
        self.http_client = http_client or HTTPClient(use_proxy=True)
        self.account_repo = account_repo or AccountRepository()
        
        # ثوابت API
        self.TOKEN_URL = "https://talabat.dh-auth.io/api/v5/oauth2/token"
        self.CLIENT_ID = "android"
        self.CLIENT_SECRET = "cX0lBlki8tP7t3jT6SPiXZGWEI0Ozqyyiwc3qeUifdXeMu8nCJ"
        
        logger.info("🔄 TokenRefreshService initialized")
        logger.info(f"⏱️ Token refresh: every {self.TOKEN_REFRESH_HOURS} hours")
        logger.info(f"⏱️ Perseus refresh: every {self.PERSEUS_REFRESH_MINUTES} minutes")
    
    def _clean_token(self, token: Optional[str]) -> Optional[str]:
        """تنظيف التوكن من أي تكرار لكلمة bearer"""
        if not token:
            return None
        while token.startswith('bearer '):
            token = token[7:]
        return token
    
    def _should_refresh_token(self, account: Account) -> bool:
        """
        التحقق مما إذا كان يجب تحديث التوكن (كل 8 ساعات)
        """
        if not account.token_timestamp:
            logger.info(f"🆕 No token timestamp for {account.email}, needs refresh")
            return True
        
        current_time = int(time.time())
        time_passed = current_time - account.token_timestamp
        
        # تحقق من 8 ساعات
        if time_passed >= self.TOKEN_REFRESH_SECONDS:
            hours_passed = time_passed / 3600
            logger.info(f"⏰ Token age: {hours_passed:.1f} hours for {account.email}, needs refresh")
            return True
        
        logger.debug(f"✅ Token still valid for {account.email} ({time_passed/3600:.1f} hours passed)")
        return False
    
    def _should_refresh_perseus(self, account: Account) -> bool:
        """
        التحقق مما إذا كان يجب تحديث Perseus IDs (كل 30 دقيقة)
        """
        if not account.perseus_updated_at:
            logger.info(f"🆕 No perseus timestamp for {account.email}, needs update")
            return True
        
        current_time = int(time.time())
        time_passed = current_time - account.perseus_updated_at
        
        # تحقق من 30 دقيقة
        if time_passed >= self.PERSEUS_REFRESH_SECONDS:
            minutes_passed = time_passed / 60
            logger.info(f"⏰ Perseus age: {minutes_passed:.1f} minutes for {account.email}, needs update")
            return True
        
        logger.debug(f"✅ Perseus still valid for {account.email} ({time_passed/60:.1f} minutes passed)")
        return False
    
    def refresh_access_token(self, account: Account) -> Optional[Tuple[str, str, int]]:
        """
        تحديث access_token باستخدام refresh_token
        """
        if not account.refresh_token:
            logger.warning(f"⚠️ No refresh token for account {account.email}")
            return None
        
        logger.info(f"🔄 Refreshing token for {account.email}")
        
        # تنظيف التوكن الحالي
        clean_token = self._clean_token(account.access_token)
        
        # تجهيز الهيدرز
        headers = {
            "accept-encoding": "gzip",
            "accept-language": "en-US",
            "appbrand": "1",
            "content-type": "application/json",
            "host": "talabat.dh-auth.io",
            "user-agent": account.user_agent ,
            "x-device": account.x_device_token ,
            "x-device-framework": "flutter",
            "x-device-id": account.x_device_id ,
            "x-device-source": "6",
            "x-device-version": "13.390",
            "x-fp-api-key": "android",
            "x-global-entity-id": "TB_KW",
            "x-perseusclientid": account.perseus_client_id ,
            "x-perseussessionid": account.perseus_session_id 
        }
        
        # تجهيز الباي لود
        payload = {
            "client_id": self.CLIENT_ID,
            "client_secret": self.CLIENT_SECRET,
            "grant_type": "refresh_token",
            "refresh_token": account.refresh_token,
            "scope": ""
        }
        
        # محاولات متعددة
        max_attempts = 3
        for attempt in range(max_attempts):
            try:
                response = self.http_client.post(
                    self.TOKEN_URL,
                    json=payload,
                    headers=headers,
                    timeout=20
                )
                
                if response.status_code == 200:
                    data = response.json()
                    new_access_token = data.get('access_token')
                    new_refresh_token = data.get('refresh_token', account.refresh_token)
                    expires_in = data.get('expires_in', 86400)
                    
                    if not new_access_token:
                        logger.error("❌ No access_token in response")
                        continue
                    
                    # تنظيف التوكن الجديد
                    new_access_token = self._clean_token(new_access_token)
                    
                    logger.success(f"✅ Token refreshed successfully for {account.email}")
                    return new_access_token, new_refresh_token, expires_in
                    
                elif response.status_code == 401:
                    logger.warning(f"⚠️ Unauthorized - refresh token may be invalid (attempt {attempt+1}/{max_attempts})")
                    if attempt < max_attempts - 1:
                        time.sleep(2)
                    continue
                else:
                    logger.error(f"❌ Token refresh failed with status {response.status_code}")
                    if attempt < max_attempts - 1:
                        time.sleep(2)
                    continue
                    
            except Exception as e:
                logger.error(f"❌ Error refreshing token (attempt {attempt+1}): {e}")
                if attempt < max_attempts - 1:
                    time.sleep(2)
                continue
        
        logger.error(f"❌ Failed to refresh token for {account.email} after {max_attempts} attempts")
        return None
    
    def update_perseus_ids(self, account: Account) -> Optional[Tuple[str, str]]:
        """
        تحديث Perseus Session و Client IDs (كل 30 دقيقة)
        """
        logger.info(f"🔄 Updating Perseus IDs for {account.email}")
        
        try:
            # توليد Perseus IDs جديدة
            new_ids = PerseusGenerator.generate_perseus_headers()
            new_session_id = new_ids["perseus-session-id"]
            new_client_id = new_ids["perseus-client-id"]
            
            logger.success(f"✅ Perseus IDs updated for {account.email}")
            logger.debug(f"  New session_id: {new_session_id[:30]}...")
            logger.debug(f"  New client_id: {new_client_id[:30]}...")
            
            return new_session_id, new_client_id
            
        except Exception as e:
            logger.error(f"❌ Error updating Perseus IDs: {e}")
            return None
    
    def ensure_valid_token(self, account: Account, force_refresh: bool = False) -> Optional[Account]:
        """
        التأكد من صحة التوكن وتحديثه إذا لزم الأمر حسب الشروط:
        - تحديث access_token كل 8 ساعات
        - تحديث Perseus IDs كل 30 دقيقة
        """
        current_time = int(time.time())
        updated = False
        
        # التحقق من وجود account صالح
        if not account or not account.id:
            logger.error("❌ Invalid account object")
            return None
        
        # 1. التحقق من تحديث التوكن (كل 8 ساعات)
        if force_refresh or self._should_refresh_token(account):
            result = self.refresh_access_token(account)
            
            if result:
                new_access, new_refresh, expires_in = result
                account.access_token = new_access
                account.refresh_token = new_refresh
                account.expires_in = expires_in
                account.token_timestamp = current_time
                updated = True
                logger.success(f"✅ Token refreshed successfully (8-hour cycle)")
            else:
                logger.error(f"❌ Failed to refresh token for {account.email}")
                return None
        
        # 2. التحقق من تحديث Perseus IDs (كل 30 دقيقة)
        if self._should_refresh_perseus(account):
            result = self.update_perseus_ids(account)
            
            if result:
                new_session, new_client = result
                account.perseus_session_id = new_session
                account.perseus_client_id = new_client
                account.perseus_updated_at = current_time
                updated = True
                logger.success(f"✅ Perseus IDs updated (30-minute cycle)")
            else:
                logger.warning(f"⚠️ Failed to update Perseus IDs for {account.email}")
        
        # 3. حفظ التغييرات في قاعدة البيانات إذا تم التحديث
        if updated:
            success = self._save_account_updates(account)
            if not success:
                logger.warning(f"⚠️ Failed to save updates to database for {account.email}")
        
        return account
    
    def _save_account_updates(self, account: Account) -> bool:
        """حفظ تحديثات الحساب في قاعدة البيانات"""
        try:
            if not account.id:
                logger.error("❌ Cannot update account without ID")
                return False
            
            update_data = {
                "access_token": account.access_token,
                "refresh_token": account.refresh_token,
                "expires_in": account.expires_in,
                "token_timestamp": account.token_timestamp,
                "perseus_session_id": account.perseus_session_id,
                "perseus_client_id": account.perseus_client_id,
                "perseus_updated_at": account.perseus_updated_at,
                "last_activity": int(time.time())
            }
            
            # إزالة القيم None
            update_data = {k: v for k, v in update_data.items() if v is not None}
            
            if not update_data:
                logger.debug("No updates to save")
                return True
            
            # تحديث في قاعدة البيانات
            result = self.account_repo.update_account(account.id, update_data, table="successful_accounts_turbo")
            
            if result:
                logger.debug(f"💾 Account updates saved to database for {account.email}")
                return True
            else:
                logger.error(f"❌ Failed to save account updates for {account.email}")
                return False
            
        except Exception as e:
            logger.error(f"❌ Failed to save account updates: {e}")
            return False
    
    def force_refresh_token(self, account: Account) -> Optional[Account]:
        """
        تحديث التوكن بالقوة (للاستخدام في حالات الطوارئ)
        """
        return self.ensure_valid_token(account, force_refresh=True)
    
    def get_token_age(self, account: Account) -> Dict[str, Any]:
        """
        الحصول على معلومات عمر التوكن و Perseus IDs
        """
        current_time = int(time.time())
        
        token_age = current_time - (account.token_timestamp or current_time)
        perseus_age = current_time - (account.perseus_updated_at or current_time)
        
        return {
            "token_age_hours": token_age / 3600,
            "token_age_minutes": token_age / 60,
            "token_needs_refresh": token_age >= self.TOKEN_REFRESH_SECONDS,
            "perseus_age_minutes": perseus_age / 60,
            "perseus_needs_refresh": perseus_age >= self.PERSEUS_REFRESH_SECONDS,
            "next_token_refresh_in": max(0, self.TOKEN_REFRESH_SECONDS - token_age),
            "next_perseus_refresh_in": max(0, self.PERSEUS_REFRESH_SECONDS - perseus_age)
        }