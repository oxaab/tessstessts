"""
خدمة تفعيل رقم الهاتف - للحسابات المفعلة في successful_accounts_turbo
نسخة مبسطة ومحسنة مثل الكود القديم
"""

import uuid
import time
import json
import re
from typing import Optional, Dict, Any, List
from loguru import logger

from models.account import Account
from clients.http_client import HTTPClient
from database.repositories.account_repository import AccountRepository
from config.constants import APIEndpoints
from exceptions.custom_exceptions import ActivationError, TokenRefreshError


class PhoneActivationService:
    """
    خدمة تفعيل رقم الهاتف - للحسابات المفعلة
    - تجلب الحسابات من successful_accounts_turbo
    - تستخدم User-Agent المظبوط من قاعدة البيانات
    - تضيف رقم الهاتف وتحدث البيانات
    - تتحقق من صحة كود OTP (6 أرقام فقط)
    """
    
    def __init__(
        self,
        http_client: HTTPClient = None,
        account_repo: AccountRepository = None
    ):
        self.http_client = http_client or HTTPClient(use_proxy=True)
        self.account_repo = account_repo or AccountRepository()
        
        # ثوابت من الريكوست الأصلي
        self.INCOGNIA_TOKEN = "p6P1XcGqa0jDTFtC9GjdjG1RGYeH36GNMA8m1rCLmAphW2QB3-T6ulQnbf5gNG5Gosnp0zRMJ7n_U-5PLfBo6LjP1UzGlyzw9vqktawL_-h_jRYf_1NcdzHelDvPTkw2ItUqVFVCBPp4L5L60isAbg"
        self.CAPTCHA_HASHKEY = "728d3c947a3f8a49f3324af14b933cdf22b81eee4ffaa13a83e36a205b89b168"
        
        logger.info("📱 PhoneActivationService initialized")
    
    def get_activated_accounts(self, limit: int = 10) -> List[Account]:
        """
        جلب الحسابات المفعلة من successful_accounts_turbo
        التي ليس لديها رقم هاتف بعد
        """
        try:
            query = """
                SELECT * FROM successful_accounts_turbo 
                WHERE (phone_number IS NULL OR phone_number = '') 
                LIMIT %s
            """
            
            rows = self.account_repo.execute_query(query, (limit,))
            
            accounts = []
            if rows:
                for row in rows:
                    try:
                        account = Account.from_db_row(row)
                        accounts.append(account)
                    except Exception as e:
                        logger.error(f"Error parsing account: {e}")
            
            logger.info(f"📊 Found {len(accounts)} activated accounts without phone numbers")
            return accounts
            
        except Exception as e:
            logger.error(f"❌ Failed to get activated accounts: {e}")
            return []
    
    def _validate_phone_number(self, phone: str) -> bool:
        """
        التحقق من صحة رقم الهاتف المصري
        """
        # رقم مصري يبدأ بـ 01 ثم 9 أرقام
        pattern = r'^01[0-9]{9}$'
        if not re.match(pattern, phone):
            logger.warning(f"⚠️ Invalid Egyptian phone number: {phone} (should be 01xxxxxxxxx)")
            return False
        return True
    
    def _validate_otp_code(self, otp_code: str) -> bool:
        """
        التحقق من صحة كود OTP (6 أرقام فقط)
        """
        if not otp_code:
            logger.warning("⚠️ No OTP code entered")
            return False
        
        if not otp_code.isdigit():
            logger.warning(f"⚠️ OTP code must contain only digits: '{otp_code}'")
            return False
        
        if len(otp_code) != 6:
            logger.warning(f"⚠️ OTP code must be exactly 6 digits: '{otp_code}' (length: {len(otp_code)})")
            return False
        
        return True
    
    def _get_otp_code_from_user(self, phone_number: str, max_attempts: int = 3) -> Optional[str]:
        """
        الحصول على كود OTP من المستخدم مع التحقق من صحته
        """
        print(f"\n📱 A verification code has been sent to {phone_number}")
        
        for attempt in range(1, max_attempts + 1):
            print(f"\n⏳ Attempt {attempt}/{max_attempts}")
            otp_code = input("✉️ Enter the 6-digit OTP code received: ").strip()
            
            if self._validate_otp_code(otp_code):
                return otp_code
            else:
                if attempt < max_attempts:
                    print("❌ Invalid code. Please enter a valid 6-digit code.")
                else:
                    print("❌ Maximum attempts reached.")
        
        logger.error(f"❌ Failed to get valid OTP code after {max_attempts} attempts")
        return None
    
    def _get_headers(
        self,
        account: Account,
        segment_token: str = None,
        correlation_id: str = None,
        captcha_token: str = None
    ) -> Dict[str, str]:
        """
        تجهيز الهيدرز لطلبات التفعيل - مثل الريكوست الأصلي تماماً
        """
        
        # استخدام User-Agent من قاعدة البيانات
        user_agent = account.user_agent
        if not user_agent:
            user_agent = "Dart/3.8 (dart:io)"
            logger.warning(f"⚠️ Using default User-Agent: {user_agent}")
        
        headers = {
            "accept-encoding": "gzip",
            "accept-language": "en-US",
            "appbrand": "1",
            "authorization": f"bearer {account.access_token}",
            "content-type": "application/json",
            "host": "api.talabat.com",
            "http2-enabled": "false",
            "tokentypekey": "jwt",
            "user-agent": user_agent,
            "x-app-version": "13.39.0",
            "x-country": "eg",
            "x-device-framework": "flutter",
            "x-device-id": account.x_device_id ,
            "x-device-source": "6",
            "x-device-version": account.os_version or "13.390",
            "x-marshmallow-version": "mm3",
            "x-perseusclientid": account.perseus_client_id ,
            "x-perseussessionid": account.perseus_session_id 
        }
        
        if segment_token:
            headers["x-segmenttoken"] = segment_token
        
        if correlation_id:
            headers["x-correlation-id"] = correlation_id
        
        if captcha_token:
            headers["x-captcha-token"] = captcha_token
            headers["x-captcha-token-hashkey"] = self.CAPTCHA_HASHKEY
        
        return headers
    
    def _refresh_token_if_needed(self, account: Account) -> Optional[Account]:
        """
        تحديث التوكن إذا كان منتهي الصلاحية أو غير صالح
        """
        from services.token_refresh_service import TokenRefreshService
        
        token_service = TokenRefreshService(account_repo=self.account_repo)
        
        # محاولة تحديث التوكن (force refresh)
        updated_account = token_service.force_refresh_token(account)
        
        if updated_account:
            logger.success(f"✅ Token refreshed successfully for {account.email}")
            return updated_account
        else:
            logger.error(f"❌ Failed to refresh token for {account.email}")
            return None
    
    def _get_segment_token(self, account: Account) -> Optional[str]:
        """
        جلب توكن السجما - مثل الريكوست الأصلي
        """
        headers = self._get_headers(account)
        headers.pop("content-type", None)
        
        params = {
            "CountryCode": "EG",
            "requestPath": "userlocation",
            "reason": "sessionId"
        }
        
        try:
            response = self.http_client.get(
                APIEndpoints.SEGMENTS_TOKEN,
                headers=headers,
                params=params,
                timeout=15
            )
            
            if response.status_code == 200:
                data = response.json()
                token = data.get('token')
                if token:
                    logger.debug(f"✅ Got segment token: {token[:30]}...")
                    return token
                else:
                    logger.warning("⚠️ No token in response")
                    return None
            
            elif response.status_code == 401:
                logger.warning("⚠️ Token expired (401), attempting to refresh...")
                
                updated_account = self._refresh_token_if_needed(account)
                
                if updated_account:
                    account.access_token = updated_account.access_token
                    headers["authorization"] = f"bearer {account.access_token}"
                    
                    time.sleep(1)
                    response2 = self.http_client.get(
                        APIEndpoints.SEGMENTS_TOKEN,
                        headers=headers,
                        params=params,
                        timeout=15
                    )
                    
                    if response2.status_code == 200:
                        data2 = response2.json()
                        token2 = data2.get('token')
                        if token2:
                            logger.success(f"✅ Got segment token after refresh")
                            return token2
                else:
                    logger.error("❌ Token refresh failed")
            
            else:
                logger.warning(f"⚠️ Failed to get segment token: {response.status_code}")
            
            return None
            
        except Exception as e:
            logger.warning(f"⚠️ Error getting segment token: {e}")
            return None
    
    def _fetch_captcha(self) -> Optional[str]:
        """
        جلب كود الكابتشا - مثل الريكوست الأصلي
        """
        try:
            response = self.http_client.get(
                APIEndpoints.CAPTCHA,
                timeout=10
            )
            
            if not response or not response.text:
                logger.warning("⚠️ Empty captcha response")
                return None
            
            data = response.json()
            token = data.get('token', '')
            
            if token:
                logger.debug(f"✅ Got captcha token: {token[:30]}...")
                return token
            else:
                logger.warning("⚠️ No captcha token in response")
                return None
            
        except Exception as e:
            logger.warning(f"⚠️ Captcha fetch failed: {e}")
            return None
    
    def request_otp(self, account: Account, phone_number: str) -> Optional[str]:
        """
        طلب كود OTP - نسخة مبسطة مثل الكود القديم
        
        Args:
            account: الحساب المراد تفعيله
            phone_number: رقم الهاتف
        
        Returns:
            verification_ticket أو None إذا فشل
        """
        logger.info(f"📱 Requesting OTP for {account.email} with phone {phone_number}")
        
        # التحقق من صحة رقم الهاتف
        if not self._validate_phone_number(phone_number):
            logger.error(f"❌ Invalid phone number format: {phone_number}")
            return None
        
        # 1. جلب توكن السجما
        segment_token = self._get_segment_token(account)
        if not segment_token:
            logger.error("❌ Failed to get segment token")
            return None
        
        # 2. جلب الكابتشا (اختياري)
        captcha_token = self._fetch_captcha()
        if not captcha_token:
            logger.warning("⚠️ No captcha token, continuing anyway...")
        
        # 3. تجهيز الطلب
        correlation_id = str(uuid.uuid4())
        headers = self._get_headers(
            account,
            segment_token=segment_token,
            correlation_id=correlation_id,
            captcha_token=captcha_token
        )
        
        payload = {
            "mobile_country_code": "20",
            "mobile_number": phone_number,
            "channel": "sms"
        }
        
        try:
            response = self.http_client.post(
                APIEndpoints.OTP_REQUEST,
                json=payload,
                headers=headers,
                timeout=20
            )
            
            # تسجيل الرد
            logger.info(f"📥 Response status: {response.status_code}")
            
            if response.status_code in [200, 201, 204]:
                data = response.json()
                ticket = data.get('verification_ticket')
                
                if ticket:
                    logger.success(f"✅ OTP sent successfully to {phone_number}")
                    logger.info(f"🎫 Verification ticket: {ticket}")
                    return ticket
                else:
                    logger.error("❌ No verification ticket in response")
                    return None
            else:
                logger.error(f"❌ OTP request failed: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"❌ Error requesting OTP: {e}")
            return None
    
    def verify_otp(self, account: Account, ticket: str, otp_code: str) -> bool:
        """
        التحقق من كود OTP - مع قبول أي استجابة 200 تحتوي على VERIFIED
        """
        # التحقق من صحة الكود
        if not self._validate_otp_code(otp_code):
            logger.error(f"❌ Invalid OTP code format: {otp_code}")
            return False
        
        logger.info(f"🔐 Verifying OTP for {account.email}")
        
        # جلب توكن سجما جديد
        segment_token = self._get_segment_token(account)
        if not segment_token:
            logger.error("❌ Failed to get segment token for verification")
            return False
        
        correlation_id = str(uuid.uuid4())
        headers = self._get_headers(
            account,
            segment_token=segment_token,
            correlation_id=correlation_id
        )
        
        payload = {
            "verification_code": otp_code,
            "verification_ticket": ticket
        }
        
        try:
            response = self.http_client.post(
                APIEndpoints.OTP_VALIDATE,
                json=payload,
                headers=headers,
                timeout=20
            )
            
            # تسجيل الرد كاملاً
            logger.info(f"📥 Response status: {response.status_code}")
            logger.info(f"📥 Response body: {response.text}")
            
            # التحقق من الاستجابة
            if response.status_code == 200:
                # ✅ الحالة 1: نجاح بدون محتوى
                if not response.text or response.text.strip() == "":
                    logger.success(f"✅ Phone verified successfully (empty response)")
                    return True
                
                # محاولة قراءة JSON
                try:
                    data = response.json()
                    
                    # ✅ الحالة 2: وجود customerId (أقوى دليل)
                    if data.get('customerId'):
                        logger.success(f"✅ Phone verified successfully! Customer ID: {data.get('customerId')}")
                        return True
                    
                    # ✅ الحالة 3: وجود verification_status = VERIFIED (من الرد الحالي)
                    if data.get('verification_status') == 'VERIFIED':
                        logger.success(f"✅ Phone verified successfully! Status: {data.get('verification_status')}")
                        return True
                    
                    # ✅ الحالة 4: وجود verified = true
                    if data.get('verified') is True:
                        logger.success(f"✅ Phone verified successfully!")
                        return True
                    
                    # ✅ الحالة 5: وجود status = success
                    if data.get('status') == 'success':
                        logger.success(f"✅ Phone verified successfully!")
                        return True
                    
                    # ✅ الحالة 6: وجود message يحتوي على success
                    if data.get('message') and 'success' in str(data.get('message')).lower():
                        logger.success(f"✅ {data.get('message')}")
                        return True
                    
                    # إذا وصلنا لهنا، الرد مش متوقع
                    logger.warning(f"⚠️ Unexpected response format: {data}")
                    
                    # نسأل المستخدم للتأكد (اختياري)
                    confirm = input("🤔 Was the phone verified? (y/n): ").strip().lower()
                    return confirm == 'y'
                    
                except json.JSONDecodeError:
                    # إذا كان النص العادي
                    response_text = response.text.lower()
                    
                    # ✅ الحالة 7: وجود success في النص
                    if "success" in response_text:
                        logger.success(f"✅ Phone verified successfully (text contains success)")
                        return True
                    
                    # ✅ الحالة 8: وجود verified في النص
                    if "verified" in response_text:
                        logger.success(f"✅ Phone verified successfully (text contains verified)")
                        return True
                    
                    # إذا كان النص لا يحتوي على معلومات واضحة
                    logger.warning(f"⚠️ Unknown response: {response.text}")
                    confirm = input("🤔 Was the phone verified? (y/n): ").strip().lower()
                    return confirm == 'y'
            
            elif response.status_code == 204:
                logger.success(f"✅ Phone verified successfully (status 204)")
                return True
            
            elif response.status_code == 400:
                logger.error(f"❌ Invalid OTP code")
                return False
            
            else:
                logger.error(f"❌ OTP verification failed: {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error verifying OTP: {e}")
            return False
    
    def activate_phone(self, account: Account, phone_number: str) -> bool:
        """
        تنفيذ عملية تفعيل الهاتف بالكامل للحسابات المفعلة
        
        Args:
            account: الحساب المفعل من successful_accounts_turbo
            phone_number: رقم الهاتف
        
        Returns:
            True إذا نجح إضافة رقم الهاتف
        """
        logger.info(f"📱 Adding phone number for activated account: {account.email}")
        logger.info(f"  📱 Device: {account.brand} {account.model}")
        logger.info(f"  🌐 User-Agent: {account.user_agent[:50] if account.user_agent else 'Not set'}...")
        
        # 1. التأكد من صحة رقم الهاتف
        if not self._validate_phone_number(phone_number):
            logger.error(f"❌ Invalid phone number: {phone_number}")
            return False
        
        # 2. طلب OTP
        ticket = self.request_otp(account, phone_number)
        if not ticket:
            logger.error("❌ Failed to request OTP")
            return False
        
        # 3. الحصول على كود OTP صحيح من المستخدم
        otp_code = self._get_otp_code_from_user(phone_number)
        if not otp_code:
            logger.error("❌ No valid OTP code provided")
            return False
        
        # 4. التحقق من الكود
        success = self.verify_otp(account, ticket, otp_code)
        
        if success:
            # 5. حفظ رقم الهاتف في قاعدة البيانات
            self._save_phone_number(account, phone_number)
            logger.success(f"✅ Phone number {phone_number} added to account {account.email}")
            return True
        else:
            logger.error(f"❌ Phone activation failed for {account.email}")
            return False
    
    def _save_phone_number(self, account: Account, phone_number: str):
        """حفظ رقم الهاتف في قاعدة البيانات (في successful_accounts_turbo)"""
        try:
            update_data = {
                "phone_number": phone_number,
                "last_activity": int(time.time())
            }
            
            self.account_repo.update_account(account.id, update_data, table="successful_accounts_turbo")
            
            logger.success(f"💾 Phone number {phone_number} saved for {account.email}")
            
        except Exception as e:
            logger.error(f"❌ Failed to save phone number: {e}")