"""
خدمة تنفيذ الطلبات - نسخة محسنة مع تحديث التوكن التلقائي
"""

from typing import Optional, Dict, Any, List
from loguru import logger
import json
import uuid
import requests
import time

from models.account import Account
from database.repositories.account_repository import AccountRepository
from config.constants import APIEndpoints
from exceptions.custom_exceptions import OrderPlacementError
from services.token_refresh_service import TokenRefreshService


class OrderPlacerService:
    """خدمة تنفيذ الطلبات - مع تحديث التوكن التلقائي"""

    def __init__(
        self,
        account_repo: AccountRepository = None,
        token_service: TokenRefreshService = None
    ):
        self.account_repo = account_repo or AccountRepository()
        self.token_service = token_service or TokenRefreshService(account_repo=self.account_repo)
        logger.info("💰 OrderPlacerService (Auto Refresh Version) initialized")

    def get_accounts_ready_for_order(self, limit: int = 10) -> List[Account]:
        """
        جلب الحسابات الجاهزة للطلب من successful_accounts_turbo
        """
        query = """
            SELECT * FROM successful_accounts_turbo 
            WHERE phone_number IS NOT NULL AND phone_number != ''
            AND address_id IS NOT NULL AND address_id != ''
            AND cart_id IS NOT NULL AND cart_id != ''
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
        
        logger.info(f"📊 Found {len(accounts)} accounts ready for order")
        return accounts

    def _clean_token(self, token: Optional[str]) -> Optional[str]:
        """تنظيف التوكن من أي تكرار لكلمة bearer"""
        if not token:
            return None
        while token.startswith('bearer '):
            token = token[7:]
        return token

    def _get_address_details(self, account: Account) -> Optional[Dict]:
        """
        جلب تفاصيل العنوان من successful_accounts_turbo
        """
        query = """
            SELECT address_id, area_id, area_name, street, building_no, floor, suite, phone_number
            FROM successful_accounts_turbo 
            WHERE id = %s
        """
        row = self.account_repo.execute_query(query, (account.id,), fetch_one=True)
        
        if row:
            return {
                "id": row.get('address_id'),
                "area_id": row.get('area_id', 7401),
                "area_name": row.get('area_name', 'Zamalek - Opera House'),
                "street": row.get('street', 'منتزة'),
                "building_no": row.get('building_no', 'hi'),
                "floor": row.get('floor', '11'),
                "suite": row.get('suite', '12'),
                "mobile_number": row.get('phone_number', account.phone_number)
            }
        return None

    def _get_headers(
        self,
        account: Account,
        segment_token: str = None
    ) -> Dict[str, str]:
        """
        تجهيز الهيدرز - مطابقة للريكويست الأصلي
        """
        clean_token = self._clean_token(account.access_token)
        
        headers = {
            "x-segmenttoken": segment_token,
            "user-agent": account.user_agent ,
            "x-perseussessionid": getattr(account, 'perseus_session_id', ""),
            "x-device-version": "13.390",
            "x-device-source": "6",
            "x-perseusclientid": account.perseus_client_id ,
            "x-country": "eg",
            "accept-encoding": "gzip",
            "authorization": f"bearer {clean_token}" if clean_token else "",
            "http2-enabled": "false",
            "content-type": "application/json",
            "tokentypekey": "jwt",
            "accept-language": "en-US",
            "appbrand": "1",
            "x-device-brand": account.brand,
            "x-device-id": account.x_device_id ,
            "host": "api.talabat.com",
            "x-device-framework": "flutter",
            "x-app-version": "13.39.0",
            "x-marshmallow-version": "mm3",
            "x-request-id": str(uuid.uuid4())
        }
        
        return {k: v for k, v in headers.items() if v is not None}

    def _get_segment_token(self, account: Account) -> Optional[str]:
        """
        جلب توكن السجما مع إعادة محاولة وتحديث التوكن تلقائياً
        """
        max_retries = 3
        for attempt in range(max_retries):
            try:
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
                
                logger.info(f"📡 Getting segment token (attempt {attempt+1}/{max_retries})...")
                response = requests.get(
                    APIEndpoints.SEGMENTS_TOKEN,
                    headers=headers,
                    params=params,
                    timeout=15
                )
                
                if response.status_code == 200:
                    token = response.json().get('token')
                    if token:
                        logger.success(f"✅ Got segment token")
                        return token
                        
                elif response.status_code == 401:
                    logger.warning("⚠️ Token expired (401), attempting to refresh...")
                    
                    # محاولة تحديث التوكن
                    updated_account = self.token_service.force_refresh_token(account)
                    if updated_account:
                        account.access_token = updated_account.access_token
                        logger.success("✅ Token refreshed, retrying segment token...")
                        continue
                    else:
                        logger.error("❌ Token refresh failed")
                        
                else:
                    logger.error(f"❌ Failed to get segment token: {response.status_code}")
                    
            except requests.exceptions.Timeout:
                logger.warning(f"⏰ Timeout on attempt {attempt+1}")
            except requests.exceptions.ConnectionError as e:
                logger.warning(f"🔌 Connection error on attempt {attempt+1}: {e}")
            except Exception as e:
                logger.error(f"❌ Error getting segment token: {e}")
            
            if attempt < max_retries - 1:
                wait_time = (attempt + 1) * 2
                logger.info(f"⏳ Waiting {wait_time}s before retry...")
                time.sleep(wait_time)
        
        logger.error("❌ Failed to get segment token after all retries")
        return None

    def place_order(self, account: Account, phone: str = None) -> bool:
        """
        تنفيذ الطلب - مطابق للريكويست الأصلي
        """
        logger.info("=" * 70)
        logger.info(f"💰 PLACING ORDER FOR: {account.email}")
        logger.info("=" * 70)
        
        # التحقق من البيانات المطلوبة
        if not account.cart_id:
            logger.error("❌ No cart_id found")
            return False
        if not account.address_id:
            logger.error("❌ No address_id found")
            return False

        # جلب تفاصيل العنوان
        address = self._get_address_details(account)
        if not address:
            logger.error("❌ No address details found")
            return False

        # جلب توكن السجما
        segment_token = self._get_segment_token(account)
        if not segment_token:
            logger.error("❌ No segment token")
            return False

        # تجهيز الهيدرز
        headers = self._get_headers(account, segment_token)
        
        # استخدام رقم الهاتف من الباراميتر أو من قاعدة البيانات
        mobile = phone or address['mobile_number']

        # تجهيز العنوان - مطابق للريكويست الأصلي
        address_v2 = {
            "id": address['id'],
            "area_id": address['area_id'],
            "area_name": address['area_name'],
            "block": "",
            "building_no": address['building_no'],
            "country_code": "20",
            "country": "20",
            "extra_directions": "",
            "floor": address['floor'],
            "judda": "",
            "latitude": 27.19681686537821,
            "longitude": 33.8404430821538,
            "mobile_number": mobile,
            "phone_number": "",
            "street": address['street'],
            "type": 1
        }

        # تجهيز الباي لود - مطابق للريكويست الأصلي
        payload = {
            "countryCode": "EG",
            "paymentMethod": 0,
            "addTPayMethod": 0,
            "binNumber": None,
            "allowDuplicateOrder": True,
            "riderTipAmount": None,
            "isCustomRiderTip": None,
            "saveRiderTipForLater": None,
            "proSubscribeChecked": False,
            "cardTokenId": None,
            "proPlanId": None,
            "isMigrated": True,
            "branchId": 770726,
            "verticalId": 1,
            "priorityLevel": "",
            "flow": None,
            "selectedAddressId": address['id'],
            "addressV2": address_v2
        }

        # تجهيز URL
        url = APIEndpoints.PLACE_ORDER.format(cart_id=account.cart_id)
        
        logger.info(f"📍 Cart ID: {account.cart_id}")
        logger.info(f"📍 Address ID: {account.address_id}")
        logger.info(f"📍 Phone: {mobile}")
        logger.info("-" * 70)
        logger.info("📤 Sending request...")

        max_retries = 3
        for attempt in range(max_retries):
            try:
                response = requests.post(
                    url,
                    json=payload,
                    headers=headers,
                    timeout=40,
                    verify=False
                )
                
                logger.info(f"📥 Status Code: {response.status_code}")
                
                if response.status_code in [200, 201, 204]:
                    logger.success("✅ Order placed successfully!")
                    try:
                        response_json = response.json()
                        logger.info(json.dumps(response_json, indent=2, ensure_ascii=False))
                    except:
                        logger.info(response.text)
                    return True
                    
                elif response.status_code == 401 and attempt < max_retries - 1:
                    logger.warning("⚠️ Unauthorized, refreshing token...")
                    updated = self.token_service.force_refresh_token(account)
                    if updated:
                        account.access_token = updated.access_token
                        headers = self._get_headers(account, segment_token)
                        continue
                        
                else:
                    logger.error(f"❌ Request failed: {response.status_code}")
                    logger.error(f"   Response: {response.text[:500]}")
                    
            except requests.exceptions.Timeout:
                logger.warning(f"⏰ Timeout on attempt {attempt+1}")
            except requests.exceptions.ConnectionError as e:
                logger.warning(f"🔌 Connection error on attempt {attempt+1}: {e}")
            except Exception as e:
                logger.error(f"❌ Error: {e}")
            
            if attempt < max_retries - 1:
                wait = (attempt + 1) * 2
                logger.info(f"⏳ Waiting {wait}s before retry...")
                time.sleep(wait)
        
        logger.error("❌ All attempts failed")
        return False