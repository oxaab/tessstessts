"""
خدمة إنشاء الحسابات - مع Timeouts محسنة
"""

import uuid
import time
import json
from typing import Optional, Dict, Any, Tuple
from loguru import logger
from faker import Faker

from models.device import DeviceGenerator, DeviceIDs
from utils.generators import (
    IDGenerator, PasswordGenerator, EmailGenerator
)
from clients.http_client import HTTPClient
from clients.proxy_manager import ProxyManager
from database.repositories.account_repository import AccountRepository
from config.constants import APIEndpoints
from exceptions.custom_exceptions import AccountCreationError, HTTPRequestError

fake_ar = Faker('ar_AA')

class AccountCreatorService:
    """خدمة إنشاء حسابات جديدة - مع Timeouts محسنة"""
    
    def __init__(
        self,
        http_client: HTTPClient = None,
        proxy_manager: ProxyManager = None,
        account_repo: AccountRepository = None
    ):
        self.http_client = http_client or HTTPClient(
            use_proxy=True,
            timeout=30,
            max_retries=3
        )
        self.proxy_manager = proxy_manager or ProxyManager()
        self.account_repo = account_repo or AccountRepository()
        
        # إعداد البروكسي لعميل HTTP
        self.http_client.proxy_manager = self.proxy_manager
        
        self.braze_api_key = "f880a0a8-df23-4a78-80ee-096cfd56ea67"
        self.braze_endpoint = "https://sdk.iad-01.braze.com/api/v3/data"
        
        # إحصائيات
        self.stats = {
            "attempts": 0,
            "success": 0,
            "failures": 0,
            "timeouts": 0
        }
    
    def _send_braze_event(self, device, device_ids: DeviceIDs):
        """إرسال حدث Braze مع timeout قصير (نتجاهل الفشل)"""
        try:
            headers = {
                "Content-Type": "application/json",
                "X-Braze-Api-Key": self.braze_api_key,
                "User-Agent": device_ids.user_agent
            }
            
            payload = {
                "api_key": self.braze_api_key,
                "device_id": device_ids.braze_id,
                "time": int(time.time()),
                "sdk_version": "40.1.1",
                "app_version": "13.39.0",
                "sdk_flavor": "flutter",
                "device": {
                    "os_version": device.os_version,
                    "carrier": device.carrier_en,
                    "brand": device.brand,
                    "model": device.model,
                    "locale": "en_US",
                    "time_zone": device.time_zone
                },
                "attributes": [{"push_token": device_ids.push_token}]
            }
            
            # timeout قصير جداً لأن Braze ليس ضرورياً
            self.http_client.post(
                self.braze_endpoint,
                json=payload,
                headers=headers,
                timeout=5  # 5 ثواني فقط
            )
            
        except Exception as e:
            logger.debug(f"Braze event failed (ignored): {e}")
    
    def _fetch_captcha(self) -> Optional[str]:
        """جلب كود الكابتشا مع timeout مناسب"""
        try:
            response = self.http_client.get(
                APIEndpoints.CAPTCHA,
                timeout=10  # 10 ثواني للكابتشا
            )
            
            if not response or not response.text:
                logger.warning("⚠️ Empty captcha response")
                return None
            
            data = response.json()
            token = data.get('token', '')
            
            if not token:
                logger.warning("⚠️ No captcha token in response")
                return None
            
            return token
            
        except HTTPRequestError as e:
            logger.warning(f"⚠️ Captcha fetch failed: {e}")
            return None
        except Exception as e:
            logger.warning(f"⚠️ Unexpected captcha error: {e}")
            return None
    
    def _register_user(
        self,
        device,
        device_ids: DeviceIDs,
        email: str,
        password: str,
        captcha: str
    ) -> Optional[Tuple[str, str, str, str, str, int]]:
        """
        تسجيل المستخدم الجديد مع Timeout محسن
        
        Returns:
            None إذا فشل، أو tuple بالبيانات
        """
        
        headers = {
            "x-perseussessionid": device_ids.perseus_session_id,
            "x-perseusclientid": device_ids.perseus_client_id,
            "x-device-id": device_ids.x_device_id,
            "x-fp-api-key": "android",
            "x-device-version": "13.390",
            "x-device-source": "6",
            "x-device-framework": "flutter",
            "content-type": "application/json",
            "x-captcha-token": captcha,
            "x-global-entity-id": "HF_EG",
            "x-request-id": str(uuid.uuid4()),
            "accept-language": "en-US",
            "appbrand": "1",
            "host": "api.talabat.com",
            "x-captcha-token-hashkey": "728d3c947a3f8a49f3324af14b933cdf22b81eee4ffaa13a83e36a205b89b168",
            "user-agent": device_ids.user_agent
        }
        
        payload = {
            "first_name": fake_ar.first_name(),
            "last_name": fake_ar.last_name(),
            "password": password,
            "registration_type": "email",
            "email": email,
            "subscriptions": {"news": True, "sms": True},
            "verification": {"code": "", "ticket": ""}
        }
        
        logger.debug(f"📧 Registering user: {email}")
        
        try:
            response = self.http_client.post(
                APIEndpoints.REGISTRATION,
                json=payload,
                headers=headers,
                timeout=20  # 20 ثانية كافية للتسجيل
            )
            
            if response.status_code not in [200, 201]:
                logger.warning(f"⚠️ Registration failed with status {response.status_code}")
                return None
            
            data = response.json()
            access_token = data.get('access_token')
            refresh_token = data.get('refresh_token', '')
            expires_in = data.get('expires_in', 86400)
            customer_id = data.get('customerId', '')
            
            if not access_token:
                logger.warning("⚠️ No access token in response")
                return None
            
            # استخراج x-device token من الهيدر
            x_device_token = response.headers.get("x-device", "")
            
            # استخراج الكوكيز
            cookies = response.cookies.get_dict()
            cookies_str = json.dumps(cookies)
            
            logger.success(f"✅ Got access_token for {email}")
            logger.info(f"📱 x-device-id: {device_ids.x_device_id}")
            logger.info(f"🔄 refresh_token: {refresh_token[:30] if refresh_token else 'N/A'}...")
            
            return access_token, refresh_token, expires_in, x_device_token, cookies_str, customer_id
            
        except HTTPRequestError as e:
            logger.warning(f"⚠️ Registration request failed: {e}")
            return None
        except Exception as e:
            logger.warning(f"⚠️ Unexpected registration error: {e}")
            return None
    
    def create_account(self) -> Optional[Dict[str, Any]]:
        """إنشاء حساب جديد مع Timeouts محسنة ومنع التجميد"""
        
        self.stats["attempts"] += 1
        
        try:
            # 1. توليد بيانات الجهاز (سريع)
            device = DeviceGenerator.generate()
            device_ids = IDGenerator.generate_device_ids(device)
            
            # 2. توليد بيانات الحساب (سريع)
            email = EmailGenerator.generate()
            password = PasswordGenerator.generate()
            
            logger.info(f"🚀 Creating account {self.stats['attempts']}: {email}")
            logger.info(f"📱 Device: {device.brand} {device.model} (Android {device.os_version})")
            
            # 3. إرسال Braze (اختياري - نتجاهل الفشل)
            self._send_braze_event(device, device_ids)
            
            # 4. جلب الكابتشا (قد يفشل)
            captcha = self._fetch_captcha()
            if not captcha:
                logger.warning("⚠️ Skipping account due to captcha failure")
                self.stats["failures"] += 1
                return None
            
            # 5. تسجيل المستخدم (قد يفشل)
            result = self._register_user(device, device_ids, email, password, captcha)
            if not result:
                logger.warning("⚠️ Skipping account due to registration failure")
                self.stats["failures"] += 1
                return None
            
            access_token, refresh_token, expires_in, x_device_token, cookies, customer_id = result
            
            # 6. تحضير بيانات الحساب للحفظ
            headers_data = {
                "x-perseussessionid": device_ids.perseus_session_id,
                "x-perseusclientid": device_ids.perseus_client_id,
                "x-device-id": device_ids.x_device_id,
                "x-device-token": x_device_token,
                "user-agent": device_ids.user_agent,
                "x-device-version": device.os_version,
                "x-device-brand": device.brand,
                "x-device-model": device.model,
                "cookies": cookies,
                "customer_id": customer_id
            }
            
            headers_json = json.dumps(headers_data, ensure_ascii=False)
            current_time = int(time.time())
            
            account_data = {
                "email": email,
                "password": password,
                "first_name": fake_ar.first_name(),
                "last_name": fake_ar.last_name(),
                "brand": device.brand,
                "model": device.model,
                "os_version": device.os_version,
                "x_device_id": device_ids.x_device_id,
                "x_device_token": x_device_token,
                "perseus_session_id": device_ids.perseus_session_id,
                "perseus_client_id": device_ids.perseus_client_id,
                "braze_id": device_ids.braze_id,
                "access_token": access_token,
                "refresh_token": refresh_token,
                "expires_in": expires_in,
                "token_timestamp": current_time,
                "headers": headers_json,
                "voucher_response": "لم يتم التجربة بعد",
                "customer_id": customer_id,
                "cookies": cookies,
                "user_agent": device_ids.user_agent
            }
            
            # 7. حفظ في قاعدة البيانات
            account_id = self.account_repo.save_new_account(account_data)
            
            if account_id:
                self.stats["success"] += 1
                logger.success(f"✅ Account {self.stats['success']} created: {email}")
                return account_data
            else:
                self.stats["failures"] += 1
                logger.error(f"❌ Failed to save to database: {email}")
                return None
            
        except Exception as e:
            self.stats["failures"] += 1
            logger.error(f"❌ Account creation failed: {e}")
            return None
    
    def get_stats(self) -> Dict[str, Any]:
        """الحصول على إحصائيات الخدمة"""
        stats = self.stats.copy()
        if self.stats["attempts"] > 0:
            stats["success_rate"] = (self.stats["success"] / self.stats["attempts"]) * 100
        return stats