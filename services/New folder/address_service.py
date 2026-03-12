"""
خدمة متخصصة في إدارة العناوين فقط - تستخدم successful_accounts_turbo
تم إضافة شرط: عدم تحديث التوكن إلا بعد مرور 8 ساعات
"""

import time
import json
import requests
from typing import Optional, Dict, Any, List
from loguru import logger

from models.account import Account
from clients.http_client import HTTPClient
from database.repositories.account_repository import AccountRepository
from config.constants import APIEndpoints, Timeouts, AddressConstants
from exceptions.custom_exceptions import AddressError
from services.token_refresh_service import TokenRefreshService


class AddressService:
    """خدمة متخصصة في إدارة العناوين - تستخدم successful_accounts_turbo"""

    # ثوابت التكوين
    MAX_RETRIES = 3
    BASE_RETRY_DELAY = 5
    REQUEST_TIMEOUT = 40
    SEGMENT_TOKEN_RETRIES = 3
    SEGMENT_TOKEN_DELAY = 3
    TOKEN_LIFETIME_SECONDS = 8 * 60 * 60  # 8 ساعات بالثواني (28,800 ثانية)

    def __init__(
        self,
        http_client: HTTPClient = None,
        account_repo: AccountRepository = None,
        token_service: TokenRefreshService = None
    ):
        self.http_client = http_client or HTTPClient(use_proxy=True)
        self.account_repo = account_repo or AccountRepository()
        self.token_service = token_service or TokenRefreshService(account_repo=self.account_repo)

        logger.info("📍 AddressService initialized (With 8-Hours Token Rule)")

    # ============================================================================
    # دوال جلب الحسابات
    # ============================================================================
    
    def get_accounts_without_address(self, limit: int = 10) -> List[Account]:
        query = """
            SELECT * FROM successful_accounts_turbo 
            WHERE (address_id IS NULL OR address_id = '')
            AND phone_number IS NOT NULL AND phone_number != ''
            LIMIT %s
        """
        rows = self.account_repo.execute_query(query, (limit,))
        accounts = []
        if rows:
            for row in rows:
                try:
                    accounts.append(Account.from_db_row(row))
                except Exception as e:
                    logger.error(f"Error parsing account: {e}")
        return accounts

    def get_accounts_ready_for_address(self, limit: int = 10) -> List[Account]:
        query = """
            SELECT * FROM successful_accounts_turbo 
            WHERE phone_number IS NOT NULL AND phone_number != ''
            AND (address_id IS NULL OR address_id = '')
            LIMIT %s
        """
        rows = self.account_repo.execute_query(query, (limit,))
        accounts = []
        if rows:
            for row in rows:
                try:
                    accounts.append(Account.from_db_row(row))
                except Exception as e:
                    logger.error(f"Error parsing account: {e}")
        return accounts

    # ============================================================================
    # دوال التحقق من الـ 8 ساعات وتحديث التوكن
    # ============================================================================

    def _should_refresh_token(self, account: Account) -> bool:
        """
        التحقق مما إذا كان قد مر 8 ساعات على آخر تحديث للتوكن
        """
        # إذا لم يكن هناك وقت مسجل، نسمح بالتحديث
        if not hasattr(account, 'token_timestamp') or not account.token_timestamp:
            logger.warning("⚠️ No token_timestamp found, allowing refresh.")
            return True

        current_time = int(time.time())
        token_age_seconds = current_time - int(account.token_timestamp)

        if token_age_seconds >= self.TOKEN_LIFETIME_SECONDS:
            logger.info(f"🕒 Token age is {token_age_seconds / 3600:.1f} hours (>= 8 hours). Refresh allowed.")
            return True
        else:
            hours_left = (self.TOKEN_LIFETIME_SECONDS - token_age_seconds) / 3600
            logger.info(f"⏳ Token is still under 8 hours old. Refresh blocked. ({hours_left:.1f} hours left)")
            return False

    def _refresh_token_and_retry(self, account: Account) -> bool:
        """تحديث التوكن وإعادة المحاولة بشرط مرور 8 ساعات"""
        if not self._should_refresh_token(account):
            logger.warning("🚫 Token refresh blocked: 8 hours have not passed yet.")
            return False

        try:
            logger.info("🔄 Attempting to refresh token...")
            updated = self.token_service.force_refresh_token(account)
            if updated:
                account.access_token = updated.access_token
                account.token_timestamp = int(time.time()) # تحديث الوقت المحلي لمنع التكرار
                logger.success("✅ Token refreshed successfully")
                return True
        except Exception as e:
            logger.error(f"❌ Token refresh failed: {e}")
        return False

    # ============================================================================
    # دوال الهيدرز والاستجابة
    # ============================================================================

    def _get_headers(self, account: Account, segment_token: str = None) -> Dict[str, str]:
        headers = {
            "x-segmenttoken": segment_token ,
            "x-perseussessionid": getattr(account, 'perseus_session_id', ""),
            "user-agent": getattr(account, 'user_agent', None) ,
            "x-device-version": "13.390",
            "x-device-source": "6",
            "x-perseusclientid": getattr(account, 'perseus_client_id', ""),
            "x-country": "eg",
            "accept-encoding": "gzip",
            "authorization": f"bearer {account.access_token}",
            "http2-enabled": "false",
            "content-type": "application/json",
            "tokentypekey": "jwt",
            "accept-language": "en-US",
            "appbrand": "1",
            "host": "userlocation.talabat.com",
            "x-device-id": getattr(account, 'x_device_id', ""),
            "x-device-framework": "flutter",
            "x-app-version": "13.39.0",
            "x-marshmallow-version": "mm3"
        }
        return {k: v for k, v in headers.items() if v}

    def _get_segment_token(self, account: Account) -> Optional[str]:
        for attempt in range(self.SEGMENT_TOKEN_RETRIES):
            try:
                headers = {
                    "accept-encoding": "gzip",
                    "accept-language": "en-US",
                    "appbrand": "1",
                    "authorization": f"bearer {account.access_token}",
                    "host": "api.talabat.com",
                    "http2-enabled": "false",
                    "platform": "android",
                    "tokentypekey": "jwt",
                    "user-agent": getattr(account, 'user_agent', None) ,
                    "x-app-version": "13.39.0",
                    "x-country": "eg",
                    "x-device-framework": "flutter",
                    "x-device-id": getattr(account, 'x_device_id', ""),
                    "x-device-source": "6",
                    "x-device-version": getattr(account, 'os_version', "13.390"),
                    "x-marshmallow-version": "mm3",
                    "x-perseusclientid": getattr(account, 'perseus_client_id', ""),
                    "x-perseussessionid": getattr(account, 'perseus_session_id', "")
                }
                
                params = {
                    "CountryCode": "EG",
                    "requestPath": "home",
                    "reason": "coordinate"
                }
                
                logger.info(f"📡 Getting segment token (attempt {attempt+1}/{self.SEGMENT_TOKEN_RETRIES})")
                
                response = self.http_client.get(
                    APIEndpoints.SEGMENTS_TOKEN,
                    headers=headers,
                    params=params,
                    timeout=Timeouts.SEGMENT_TOKEN
                )
                
                if response.status_code == 200:
                    token = response.json().get('token')
                    if token:
                        logger.success(f"✅ Got segment token: {token[:30]}...")
                        return token
                        
                elif response.status_code == 401:
                    logger.warning("⚠️ Received 401 Unauthorized for segment token.")
                    if self._refresh_token_and_retry(account):
                        continue
                    else:
                        logger.error("🚫 Cannot recover from 401 because 8 hours have not passed.")
                        return None
                
                elif response.status_code == 429:
                    wait = self.SEGMENT_TOKEN_DELAY * 2
                    logger.warning(f"⚠️ Rate limited, waiting {wait}s...")
                    time.sleep(wait)
                    continue
                    
            except Exception as e:
                logger.error(f"❌ Error getting segment token: {e}")
            
            if attempt < self.SEGMENT_TOKEN_RETRIES - 1:
                wait = self.SEGMENT_TOKEN_DELAY * (attempt + 1)
                time.sleep(wait)
        
        logger.error("❌ Failed to get segment token after all retries")
        return None

    def _save_full_address_data(self, account: Account, address_data: Dict, address_id: str) -> bool:
        try:
            update_data = {
                "address_id": address_id,
                "area_id": address_data.get('area_id', 7401),
                "area_name": address_data.get('area_name', ''),
                "street": address_data.get('street', 'منتزة'),
                "building_no": address_data.get('building_no', 'hi'),
                "floor": address_data.get('floor', '11'),
                "suite": address_data.get('suite', '12'),
                "address_created_at": int(time.time())
            }
            update_data = {k: v for k, v in update_data.items() if v is not None}
            
            result = self.account_repo.update_account(
                account.id,
                update_data,
                table="successful_accounts_turbo"
            )
            
            if result:
                logger.success(f"💾 Full address data saved for {account.email}")
                return True
            return False
            
        except Exception as e:
            logger.error(f"❌ Failed to save full address data: {e}")
            return False

    def _handle_api_response(self, response, account: Account, headers: Dict) -> tuple:
        status = response.status_code
        
        if status in [200, 201]:
            try:
                data = response.json()
                address_id = data.get('result', {}).get('id')
                if address_id:
                    return address_id, False, None
                return None, False, "No address ID in response"
            except json.JSONDecodeError:
                return None, False, f"Invalid JSON response: {response.text[:200]}"
        
        elif status == 401:
            logger.warning("⚠️ Received 401 Unauthorized during address addition.")
            if self._refresh_token_and_retry(account):
                headers["authorization"] = f"bearer {account.access_token}"
                return None, True, "Token refreshed, retry"
            return None, False, "Token refresh blocked (Under 8 hours)"
        
        elif status == 400:
            return None, False, f"Bad request: {response.text[:200]}"
        elif status == 429:
            return None, True, "Rate limited"
        else:
            return None, status < 500, f"HTTP {status}: {response.text[:200]}"

    # ============================================================================
    # الدوال الرئيسية لإضافة العنوان
    # ============================================================================

    def add_address(
        self,
        account: Account,
        phone: str,
        area_id: int = 7401,
        street: str = "منتزة",
        building_no: str = "hi",
        floor: str = "11",
        suite: str = "12"
    ) -> Optional[str]:
        logger.info(f"📍 Adding address for {account.email}")
        
        # التأكد من التوكن (سيتم التحديث فقط إذا مر 8 ساعات أو إذا لم يكن هناك توكن من الأساس)
        if self._should_refresh_token(account):
            account = self.token_service.ensure_valid_token(account)
            
        if not account or not getattr(account, 'access_token', None):
            logger.error("❌ Account token missing or invalid")
            return None

        segment_token = self._get_segment_token(account)
        if not segment_token:
            return None

        headers = self._get_headers(account, segment_token)
        payload = {
            "type": 1,
            "latitude": 27.19681686537821,
            "longitude": 33.8404430821538,
            "building_no": building_no,
            "suite": suite,
            "floor": floor,
            "mobile_number": phone,
            "street": street,
            "country_code": "+20",
            "extra_directions": "",
            "profile_name": "",
            "area_id": area_id,
            "new_address_form": True,
            "country": 9
        }

        for attempt in range(self.MAX_RETRIES):
            try:
                logger.info(f"📤 Sending address request (attempt {attempt+1}/{self.MAX_RETRIES})")
                
                response = self.http_client.post(
                    APIEndpoints.ADDRESS,
                    json=payload,
                    headers=headers,
                    timeout=self.REQUEST_TIMEOUT
                )
                
                address_id, should_retry, error = self._handle_api_response(response, account, headers)
                
                if address_id:
                    self._save_full_address_data(account, response.json().get('result', {}), address_id)
                    logger.success(f"✅ Address {address_id} added and saved")
                    return address_id
                
                if not should_retry or attempt == self.MAX_RETRIES - 1:
                    logger.error(f"❌ {error}")
                    return None
                
                wait = self.BASE_RETRY_DELAY * (attempt + 1)
                logger.info(f"⏳ {error}, waiting {wait}s before retry...")
                time.sleep(wait)
                
            except Exception as e:
                logger.error(f"❌ Error on attempt {attempt+1}: {e}")
                if attempt < self.MAX_RETRIES - 1:
                    time.sleep(self.BASE_RETRY_DELAY * (attempt + 1))
        
        return None

    def add_address_direct(
        self,
        account: Account,
        phone: str
    ) -> Optional[str]:
        logger.info(f"📍 Adding address for {account.email} (direct)")
        
        if self._should_refresh_token(account):
            account = self.token_service.ensure_valid_token(account)
            
        if not account or not getattr(account, 'access_token', None):
            return None

        segment_token = self._get_segment_token(account)
        if not segment_token:
            return None

        headers = self._get_headers(account, segment_token)
        payload = {
            "type": 1,
            "latitude": 27.19681686537821,
            "longitude": 33.8404430821538,
            "building_no": "hi",
            "suite": "12",
            "floor": "11",
            "street": "12",
            "mobile_number": phone,
            "country_code": "+20",
            "extra_directions": "",
            "profile_name": "Apartment",
            "area_id": 7401,
            "new_address_form": True,
            "country": 9
        }

        for attempt in range(self.MAX_RETRIES):
            try:
                logger.info(f"📤 Direct request (attempt {attempt+1}/{self.MAX_RETRIES})")
                
                response = requests.post(
                    APIEndpoints.ADDRESS,
                    json=payload,
                    headers=headers,
                    timeout=self.REQUEST_TIMEOUT,
                    verify=False
                )
                
                address_id, should_retry, error = self._handle_api_response(response, account, headers)
                
                if address_id:
                    self._save_full_address_data(account, response.json().get('result', {}), address_id)
                    logger.success(f"✅ Address {address_id} added and saved")
                    return address_id
                
                if not should_retry or attempt == self.MAX_RETRIES - 1:
                    logger.error(f"❌ {error}")
                    return None
                
                wait = self.BASE_RETRY_DELAY * (attempt + 1)
                time.sleep(wait)
                
            except Exception as e:
                logger.error(f"❌ Error: {e}")
                if attempt < self.MAX_RETRIES - 1:
                    time.sleep(self.BASE_RETRY_DELAY * (attempt + 1))
        
        return None