"""
خدمة متخصصة في تطبيق القسيمة على السلة - الإصدار المتقدم
تتكامل تماماً مع قاعدة بيانات successful_accounts_turbo
وتقوم بتطبيق القسيمة على السلة الموجودة (PUT request)
"""

import time
import json
import uuid
import datetime
import os
from typing import Optional, Dict, Any, List, Tuple
from loguru import logger

from models.account import Account
from clients.http_client import HTTPClient
from database.repositories.account_repository import AccountRepository
from config.constants import APIEndpoints, Timeouts
from exceptions.custom_exceptions import VoucherApplyError
from services.token_refresh_service import TokenRefreshService


class ApplyVoucherService:
    """خدمة تطبيق القسيمة على السلة - تستخدم successful_accounts_turbo (PUT request)"""

    MAX_RETRIES = 3
    BASE_RETRY_DELAY = 2
    RATE_LIMIT_DELAY = 5

    def __init__(
        self,
        http_client: HTTPClient = None,
        account_repo: AccountRepository = None,
        token_service: TokenRefreshService = None
    ):
        self.http_client = http_client or HTTPClient(use_proxy=True)
        self.account_repo = account_repo or AccountRepository()
        self.token_service = token_service or TokenRefreshService(account_repo=self.account_repo)

        logger.info("🎫 ApplyVoucherService (PUT Version - DB Synced) initialized")

    # ============================================================================
    # دوال جلب الحسابات
    # ============================================================================

    def get_accounts_ready_for_voucher(self, limit: int = 10) -> List[Account]:
        """
        جلب الحسابات الجاهزة لتطبيق القسيمة (لديها سلة وقسيمة صالحة)
        """
        query = """
            SELECT * FROM successful_accounts_turbo 
            WHERE cart_id IS NOT NULL AND cart_id != ''
            AND voucher_response IS NOT NULL AND voucher_response != '' 
            AND voucher_response != 'لم يتم التجربة بعد'
            LIMIT %s
        """
        rows = self.account_repo.execute_query(query, (limit,))
        
        accounts = []
        if rows:
            for row in rows:
                try:
                    account = Account.from_db_row(row)
                    if self._extract_voucher_id(account) and account.cart_id:
                        accounts.append(account)
                        logger.debug(f"✅ Account {account.email} ready for voucher")
                except Exception as e:
                    logger.error(f"Error parsing account: {e}")
        
        logger.info(f"📊 Found {len(accounts)} accounts ready for voucher application")
        return accounts

    def get_account_by_id(self, account_id: int) -> Optional[Account]:
        """جلب حساب محدد من قاعدة البيانات"""
        query = "SELECT * FROM successful_accounts_turbo WHERE id = %s"
        row = self.account_repo.execute_query(query, (account_id,), fetch_one=True)
        
        if row:
            try:
                return Account.from_db_row(row)
            except Exception as e:
                logger.error(f"Error parsing account: {e}")
        return None

    def check_accounts_status(self, limit: int = 10) -> None:
        """التحقق من حالة الحسابات للتصحيح"""
        query = """
            SELECT 
                id, email, cart_id, address_id, phone_number,
                CASE WHEN cart_id IS NOT NULL AND cart_id != '' THEN '✅' ELSE '❌' END as has_cart,
                CASE WHEN address_id IS NOT NULL AND address_id != '' THEN '✅' ELSE '❌' END as has_address,
                CASE WHEN phone_number IS NOT NULL AND phone_number != '' THEN '✅' ELSE '❌' END as has_phone
            FROM successful_accounts_turbo 
            LIMIT %s
        """
        rows = self.account_repo.execute_query(query, (limit,))
        
        if rows:
            logger.info("📋 Accounts Status:")
            logger.info("-" * 100)
            logger.info(f"{'ID':<5} {'Email':<30} {'Cart':<5} {'Addr':<5} {'Phone':<5}")
            logger.info("-" * 100)
            for row in rows:
                logger.info(f"{row['id']:<5} {row['email']:<30} {row['has_cart']:<5} {row['has_address']:<5} {row['has_phone']:<5}")
            logger.info("-" * 100)

    # ============================================================================
    # دوال مساعدة
    # ============================================================================

    def _clean_token(self, token: Optional[str]) -> Optional[str]:
        """تنظيف التوكن من أي تكرار لكلمة bearer"""
        if not token:
            return None
        if token.startswith('Bearer '):
            token = token[7:]
        while token.startswith('bearer '):
            token = token[7:]
        return token

    def _get_headers(self, account: Account) -> Dict[str, str]:
        """
        تجهيز الهيدرز - متوافق مع أعمدة قاعدة البيانات الخاصة بك
        """
        clean_token = self._clean_token(account.access_token)
        
        headers = {
            "accept-encoding": "gzip",
            "accept-language": "ar-KW",
            "appbrand": "1",
            "authorization": f"Bearer {clean_token}" if clean_token else "",
            "content-type": "application/json",
            "host": "api.talabat.com",
            "http2-enabled": "false",
            "tokentypekey": "jwt",
            "user-agent": getattr(account, 'user_agent', None) or "Dalvik/2.1.0 (Linux; U; Android 12; iPhone15Pro Build/SKQ1.211230.001)",
            "x-app-version": "13.39.0",
            "x-country": "eg",
            "x-device-framework": "flutter",
            "x-device-id": getattr(account, 'x_device_id', ""),
            "x-device-source": "6",
            "x-device-version": "13.390",
            "x-marshmallow-version": "mm3",
            "x-perseusclientid": getattr(account, 'perseus_client_id', ""),
            "x-perseussessionid": getattr(account, 'perseus_session_id', ""),
            "x-request-id": str(uuid.uuid4())
        }
        
        # استخدام refresh_token الموجود في الداتا بيز كـ segment token
        if getattr(account, 'refresh_token', None):
            headers["x-segmenttoken"] = account.refresh_token
        
        return {k: v for k, v in headers.items() if v}

    def _extract_voucher_id(self, account: Account) -> Optional[str]:
        """استخراج voucher_id من voucher_response"""
        if not getattr(account, 'voucher_response', None) or account.voucher_response == "لم يتم التجربة بعد":
            return None
            
        try:
            v_data = json.loads(account.voucher_response)
            voucher_id = v_data.get("result", {}).get("customerVoucherId")
            if voucher_id:
                logger.debug(f"✅ Extracted voucher_id: {voucher_id[:20]}...")
                return voucher_id
        except Exception as e:
            logger.error(f"Error extracting voucher_id: {e}")
        return None

    def _build_payload(self, account: Account) -> Dict:
        """
        بناء الباي لود - يتم استخدام الأعمدة المحددة في قاعدة البيانات بدقة
        (area_id, area_name, street, building_no, floor, suite, customer_id, address_id, phone_number)
        """
        return {
            "countryCode": "EG",
            "deviceLatitude": 0.0,
            "deviceLongitude": 0.0,
            "paymentMethod": 0,
            "addTPayMethod": 0,
            "riderTipAmount": None,
            "isCustomRiderTip": None,
            "saveRiderTipForLater": None,
            "proSubscribeChecked": False,
            "walletBalance": None,
            "isMigrated": True,
            "branchId": 770726,
            "verticalId": 1,
            "binNumber": None,
            "hasDues": False,
            "paySupportsTPro": False,
            "binVoucherEligible": False,
            "isCashFeesEligible": False,
            "riderTip": False,
            "subscription": False,
            "selectedAddressId": getattr(account, 'customer_id', ""),
            "addressV2": {
                "id": getattr(account, 'address_id', ""),
                "area_id": getattr(account, 'area_id', 7401),
                "area_name": getattr(account, 'area_name', "El Hadaba"),
                "block": "منتزة",
                "building_no": getattr(account, 'building_no', "11"),
                "country_code": "20",
                "country": "20",
                "extra_directions": getattr(account, 'suite', "hi"),
                "floor": getattr(account, 'floor', "12"),
                "judda": "",
                "latitude": 27.196817,
                "longitude": 33.840443,
                "mobile_number": getattr(account, 'phone_number', ""),
                "phone_number": "",
                "street": getattr(account, 'street', "بكر بن عبد مناة"),
                "type": 1
            }
        }

    def _save_response(self, response_data: Dict, account: Account, request_info: Dict) -> str:
        """حفظ الاستجابة في ملف"""
        log_dir = "voucher_logs"
        os.makedirs(log_dir, exist_ok=True)
        
        output = {
            "response": response_data,
            "request_info": request_info,
            "account": {
                "id": account.id,
                "email": account.email,
                "customer_id": getattr(account, 'customer_id', ""),
                "cart_id": getattr(account, 'cart_id', "")
            },
            "timestamp": datetime.datetime.now().isoformat()
        }
        
        filename = f"{log_dir}/apply_voucher_{account.id}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(output, f, ensure_ascii=False, indent=2)
        
        logger.info(f"✅ Response saved: {filename}")
        return filename

    # ============================================================================
    # الدالة الرئيسية لتطبيق القسيمة (PUT)
    # ============================================================================

    def apply_voucher_to_cart(
        self,
        account: Account,
        save_response: bool = True
    ) -> Tuple[bool, str, Optional[Dict]]:
        """
        تطبيق القسيمة على السلة - PUT request
        """
        logger.info("=" * 70)
        logger.info(f"🎫 APPLYING VOUCHER (PUT) FOR: {account.email}")
        logger.info("=" * 70)
        
        # التحقق من البيانات المطلوبة
        if not getattr(account, 'cart_id', None):
            error_msg = "❌ No cart_id found"
            logger.error(error_msg)
            return False, error_msg, None
        
        voucher_id = self._extract_voucher_id(account)
        if not voucher_id:
            error_msg = "❌ No valid voucher_id found"
            logger.error(error_msg)
            return False, error_msg, None
        
        if not getattr(account, 'address_id', None):
            error_msg = "❌ No address_id found"
            logger.error(error_msg)
            return False, error_msg, None
        
        # التأكد من صحة التوكن
        account = self.token_service.ensure_valid_token(account)
        if not account:
            error_msg = "❌ Account token invalid"
            logger.error(error_msg)
            return False, error_msg, None
        
        # تجهيز الهيدرز
        headers = self._get_headers(account)
        
        # بناء URL - PUT request
        url = f"https://api.talabat.com/ccx/v1/{account.cart_id}/applyVoucher/{voucher_id}?isMigrated=true&verticalId=1"
        
        logger.info(f"📍 Cart ID: {account.cart_id}")
        logger.info(f"🎫 Voucher ID: {voucher_id}")
        logger.info(f"📍 Address ID: {account.address_id}")
        logger.info(f"📞 Phone: {account.phone_number}")
        logger.info(f"🔗 URL: {url}")
        logger.info(f"Method: PUT")
        
        # بناء الباي لود
        payload = self._build_payload(account)
        
        # تجميع معلومات الطلب
        request_info = {
            "url": url,
            "method": "PUT",
            "headers": {k: v for k, v in headers.items() if k != "authorization"},
            "payload": payload,
            "cart_id": account.cart_id,
            "voucher_id": voucher_id
        }
        
        # محاولات متعددة
        for attempt in range(self.MAX_RETRIES):
            try:
                logger.info(f"📤 Sending PUT request (attempt {attempt+1}/{self.MAX_RETRIES})")
                
                response = self.http_client.put(
                    url,
                    json=payload,
                    headers=headers,
                    timeout=Timeouts.CART
                )
                
                logger.info(f"📥 Response Status: {response.status_code}")
                
                # قراءة الاستجابة
                response_data = None
                try:
                    response_data = response.json()
                    logger.info(f"📥 Response: {json.dumps(response_data, indent=2, ensure_ascii=False)[:500]}")
                except:
                    logger.info(f"📥 Response: {response.text[:500]}")
                
                # معالجة النتيجة
                if response.status_code == 200:
                    success_msg = f"✅ Voucher applied successfully to cart {account.cart_id}"
                    logger.success(success_msg)
                    
                    if save_response and response_data:
                        self._save_response(response_data, account, request_info)
                    
                    return True, success_msg, response_data
                    
                elif response.status_code == 401:
                    logger.warning("⚠️ Unauthorized, refreshing token...")
                    updated = self.token_service.force_refresh_token(account)
                    if updated:
                        account.access_token = updated.access_token
                        headers = self._get_headers(account)
                        continue
                
                elif response.status_code == 400:
                    error_msg = f"❌ Bad request (400)"
                    if response_data:
                        if response_data.get('message'):
                            error_msg += f": {response_data['message']}"
                        elif response_data.get('errors'):
                            error_msg += f": {response_data['errors']}"
                    logger.error(error_msg)
                    
                    if save_response and response_data:
                        self._save_response(response_data, account, request_info)
                    
                    return False, error_msg, response_data
                
                elif response.status_code == 404:
                    error_msg = "❌ Cart or voucher not found (404)"
                    logger.error(error_msg)
                    return False, error_msg, response_data
                
                elif response.status_code == 429:
                    logger.warning(f"⚠️ Rate limited, waiting {self.RATE_LIMIT_DELAY}s...")
                    time.sleep(self.RATE_LIMIT_DELAY)
                    continue
                
                else:
                    error_msg = f"❌ Request failed with status {response.status_code}"
                    logger.error(error_msg)
                    
                    if save_response and response_data:
                        self._save_response(response_data, account, request_info)
                    
                    return False, error_msg, response_data
                    
            except Exception as e:
                logger.error(f"❌ Error on attempt {attempt+1}: {e}")
            
            if attempt < self.MAX_RETRIES - 1:
                time.sleep(self.BASE_RETRY_DELAY * (attempt + 1))
        
        error_msg = "❌ All attempts failed"
        logger.error(error_msg)
        return False, error_msg, None

    def apply_voucher_by_id(self, account_id: int, save_response: bool = True) -> Tuple[bool, str, Optional[Dict]]:
        """تطبيق القسيمة على حساب محدد باستخدام ID"""
        account = self.get_account_by_id(account_id)
        if not account:
            return False, f"❌ Account with ID {account_id} not found", None
        
        return self.apply_voucher_to_cart(account, save_response)