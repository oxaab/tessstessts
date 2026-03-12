"""
خدمة فحص القسائم - النسخة النهائية مع التصنيف الصحيح
"""

from typing import Optional, List
from loguru import logger
import json
import time

from models.account import Account
from clients.http_client import HTTPClient
from clients.proxy_manager import ProxyManager
from database.repositories.account_repository import AccountRepository
from config.constants import APIEndpoints, VoucherStatus
from exceptions.custom_exceptions import VoucherCheckError
from services.token_refresh_service import TokenRefreshService


class VoucherCheckerService:
    """خدمة فحص صحة القسائم - مع التصنيف الصحيح"""
    
    def __init__(
        self,
        http_client: HTTPClient = None,
        proxy_manager: ProxyManager = None,
        account_repo: AccountRepository = None,
        token_service: TokenRefreshService = None
    ):
        self.http_client = http_client or HTTPClient(use_proxy=True)
        self.proxy_manager = proxy_manager or ProxyManager()
        self.account_repo = account_repo or AccountRepository()
        self.token_service = token_service or TokenRefreshService(account_repo=self.account_repo)
        self.http_client.proxy_manager = self.proxy_manager
    
    def get_untested_accounts(self, limit: int = 10) -> List[Account]:
        """
        جلب الحسابات غير المختبرة من accounts_turbo
        """
        return self.account_repo.get_untested_accounts(limit=limit)
    
    def _ensure_valid_token(self, account: Account) -> Optional[Account]:
        """
        التأكد من صحة التوكن وتحديثه إذا لزم الأمر
        """
        if account.is_token_expired():
            logger.info(f"⏰ Token expired for {account.email}, refreshing...")
            updated_account = self.token_service.ensure_valid_token(account)
            if updated_account:
                logger.success(f"✅ Token refreshed successfully")
                return updated_account
            else:
                logger.error(f"❌ Failed to refresh token")
                return None
        return account
    
    def _clean_token(self, token: Optional[str]) -> Optional[str]:
        """
        تنظيف التوكن من أي تكرار لكلمة bearer
        """
        if not token:
            return None
        
        # إزالة أي تكرار لكلمة bearer
        while token.startswith('bearer '):
            token = token[7:]
        
        return token
    
    def _get_headers(self, account: Account, segment_token: str = None) -> dict:
        """
        تجهيز الهيدرز كاملة - مع التأكد من عدم تكرار bearer
        """
        # تنظيف التوكن أولاً
        clean_token = self._clean_token(account.access_token)
        
        headers = {
            "accept-encoding": "gzip",
            "accept-language": "en-US",
            "appbrand": "1",
            "authorization": f"bearer {clean_token}" if clean_token else "",
            "content-type": "application/json",
            "host": "loyalty.talabat.com",
            "http2-enabled": "false",
            "tokentypekey": "jwt",
            "user-agent": account.user_agent ,
            "x-app-version": "13.39.0",
            "x-country": "eg",
            "x-device-framework": "flutter",
            "x-device-id": account.x_device_id ,
            "x-device-source": "6",
            "x-device-version": "13.390",
            "x-marshmallow-version": "mm3",
            "x-perseusclientid": account.perseus_client_id ,
            "x-perseussessionid": account.perseus_session_id 
        }
        
        if segment_token:
            headers["x-segmenttoken"] = segment_token
        
        # إزالة أي هيدرز قيمتها None أو فارغة
        return {k: v for k, v in headers.items() if v}
    
    def _get_segment_token(self, account: Account) -> Optional[str]:
        """
        جلب توكن السجما - مع معالجة التوكن بشكل صحيح
        """
        clean_token = self._clean_token(account.access_token)
        
        headers = {
            "accept-encoding": "gzip",
            "accept-language": "en-US",
            "appbrand": "1",
            "authorization": f"bearer {clean_token}" if clean_token else "",
            "host": "api.talabat.com",
            "http2-enabled": "false",
            "platform": "android",
            "tokentypekey": "jwt",
            "user-agent": account.user_agent ,
            "x-app-version": "13.39.0",
            "x-country": "eg",
            "x-device-framework": "flutter",
            "x-device-id": account.x_device_id ,
            "x-device-source": "6",
            "x-device-version": "13.390",
            "x-marshmallow-version": "mm3",
            "x-perseusclientid": account.perseus_client_id ,
            "x-perseussessionid": account.perseus_session_id 
        }
        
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
                timeout=20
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
                logger.warning("⚠️ Token expired (401), refreshing...")
                
                # تحديث التوكن
                updated_account = self.token_service.force_refresh_token(account)
                
                if updated_account:
                    account.access_token = updated_account.access_token
                    clean_token = self._clean_token(account.access_token)
                    headers["authorization"] = f"bearer {clean_token}"
                    
                    # محاولة ثانية
                    time.sleep(1)
                    response2 = self.http_client.get(
                        APIEndpoints.SEGMENTS_TOKEN,
                        headers=headers,
                        params=params,
                        timeout=20
                    )
                    
                    if response2.status_code == 200:
                        data2 = response2.json()
                        token2 = data2.get('token')
                        if token2:
                            logger.success(f"✅ Got segment token after refresh")
                            return token2
            
            logger.error(f"❌ Failed to get segment token: {response.status_code}")
            return None
            
        except Exception as e:
            logger.error(f"❌ Error getting segment token: {e}")
            return None
    
    def _redeem_voucher(self, account: Account, segment_token: str, promo_code: str) -> dict:
        """
        محاولة استخدام القسيمة - مع معالجة التوكن بشكل صحيح
        """
        url = "https://loyalty.talabat.com/api/v3/me/promo-codes/redeem"
        
        headers = self._get_headers(account, segment_token)
        
        payload = {
            "promoCode": promo_code,
            "country": 9
        }
        
        # طباعة الريكويست كاملاً للتصحيح
        logger.info("=" * 70)
        logger.info("📤 REQUEST DETAILS:")
        logger.info("=" * 70)
        logger.info(f"URL: {url}")
        logger.info(f"Method: POST")
        logger.info("-" * 70)
        logger.info("HEADERS:")
        for key, value in headers.items():
            if key == "authorization":
                # إخفاء معظم التوكن للخصوصية
                visible_part = value[:30] + "..." if len(value) > 30 else value
                logger.info(f"  {key}: {visible_part}")
            else:
                logger.info(f"  {key}: {value}")
        logger.info("-" * 70)
        logger.info("PAYLOAD:")
        logger.info(json.dumps(payload, indent=2))
        logger.info("=" * 70)
        
        try:
            response = self.http_client.post(
                url,
                json=payload,
                headers=headers,
                timeout=25
            )
            
            # طباعة الرد كاملاً
            logger.info("=" * 70)
            logger.info("📥 RESPONSE DETAILS:")
            logger.info("=" * 70)
            logger.info(f"Status Code: {response.status_code}")
            logger.info("-" * 70)
            logger.info("Response Headers:")
            for key, value in response.headers.items():
                logger.info(f"  {key}: {value}")
            logger.info("-" * 70)
            logger.info("Response Body:")
            try:
                # محاولة تنسيق JSON
                response_json = response.json()
                logger.info(json.dumps(response_json, indent=2, ensure_ascii=False))
            except:
                # إذا لم يكن JSON، اعرض النص العادي
                logger.info(response.text)
            logger.info("=" * 70)
            
            # إذا كان الخطأ 401، نحاول تحديث التوكن
            if response.status_code == 401:
                logger.warning("⚠️ Token expired during redemption, refreshing...")
                
                updated_account = self.token_service.force_refresh_token(account)
                
                if updated_account:
                    account.access_token = updated_account.access_token
                    # إنشاء هيدرز جديدة بالكامل بدلاً من تعديل القديمة
                    headers = self._get_headers(account, segment_token)
                    
                    # محاولة ثانية
                    logger.info("🔄 Retrying voucher redemption...")
                    response = self.http_client.post(
                        url,
                        json=payload,
                        headers=headers,
                        timeout=25
                    )
            
            return {
                "status_code": response.status_code,
                "text": response.text,
                "headers": dict(response.headers)
            }
            
        except Exception as e:
            logger.error(f"❌ Error redeeming voucher: {e}")
            return {
                "status_code": 0,
                "text": str(e),
                "headers": {}
            }
    
    def check_voucher(self, account: Account, promo_code: str) -> bool:
        """
        فحص قسيمة لحساب معين
        """
        logger.info(f"🔍 Checking voucher for {account.email}")
        logger.info(f"  🆔 Customer ID: {account.customer_id}")
        logger.info(f"  📱 Device: {account.brand} {account.model}")
        logger.info(f"  🌐 User-Agent: {account.user_agent[:50] if account.user_agent else 'Not set'}...")
        
        try:
            # 1. التأكد من صحة التوكن
            account = self._ensure_valid_token(account)
            if not account:
                logger.error(f"❌ Cannot check voucher: invalid token")
                # نقل الحساب للفاشل
                self.account_repo.mark_voucher_result(
                    account, 
                    False, 
                    "Token validation failed"
                )
                return False
            
            # 2. جلب توكن السجما
            segment_token = self._get_segment_token(account)
            if not segment_token:
                logger.error("❌ Failed to get segment token")
                self.account_repo.mark_voucher_result(
                    account, 
                    False, 
                    "Failed to get segment token"
                )
                return False
            
            # 3. تطبيق القسيمة
            result = self._redeem_voucher(account, segment_token, promo_code)
            
            # 4. تحليل النتيجة
            is_success = False
            response_text = result['text']
            status_code = result['status_code']
            
            if status_code == 200:
                if '"isSuccess":true' in response_text:
                    is_success = True
                    logger.success(f"💰✅ Voucher {promo_code} is VALID for {account.email}")
                    
                    # استخراج تفاصيل القسيمة
                    try:
                        data = json.loads(response_text)
                        if data.get('result'):
                            voucher_id = data['result'].get('customerVoucherId', '')
                            title = data['result'].get('title', '')
                            discount = data['result'].get('discountValue', '')
                            min_order = data['result'].get('minOrderValue', '')
                            
                            logger.info(f"  🎫 Voucher ID: {voucher_id}")
                            logger.info(f"  📝 Title: {title}")
                            logger.info(f"  💵 Discount: {discount} EGP")
                            logger.info(f"  📦 Min Order: {min_order} EGP")
                    except Exception as e:
                        logger.debug(f"Could not parse voucher details: {e}")
                        
                else:
                    logger.info(f"❌ Voucher {promo_code} is INVALID (response indicates failure)")
                    
            elif status_code == 400:
                logger.error(f"❌ Bad Request (400) - تفاصيل الخطأ:")
                try:
                    data = json.loads(response_text)
                    if data.get('message'):
                        logger.error(f"   Message: {data['message']}")
                    if data.get('errors'):
                        logger.error(f"   Errors: {data['errors']}")
                    if data.get('errorCode'):
                        logger.error(f"   Error Code: {data['errorCode']}")
                except:
                    logger.error(f"   Response: {response_text[:200]}")
                    
                if "already redeemed" in response_text.lower():
                    logger.info(f"   ⚠️ Voucher already redeemed for {account.email}")
                elif "minimum order" in response_text.lower():
                    logger.info(f"   ⚠️ Minimum order value not met")
                elif "expired" in response_text.lower():
                    logger.info(f"   ⚠️ Voucher expired")
                elif "not applicable" in response_text.lower():
                    logger.info(f"   ⚠️ Voucher not applicable for this account")
                elif "cannot use this voucher" in response_text.lower():
                    logger.info(f"   ⚠️ Voucher cannot be used by this account")
            else:
                logger.info(f"❌ Voucher check failed with status {status_code}")
            
            # 5. نقل الحساب للجدول المناسب
            if is_success:
                logger.success(f"✅ Voucher is valid - Moving to successful_accounts_turbo")
            else:
                logger.warning(f"⚠️ Voucher is invalid - Moving to failed_accounts_turbo")
            
            self.account_repo.mark_voucher_result(account, is_success, response_text)
            
            return is_success
            
        except Exception as e:
            logger.error(f"❌ Voucher check failed for {account.email}: {e}")
            self.account_repo.mark_voucher_result(
                account, 
                False, 
                f"Error: {str(e)}"
            )
            return False