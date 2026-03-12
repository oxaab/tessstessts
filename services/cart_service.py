"""
خدمة متخصصة في إدارة سلة التسوق فقط - تستخدم successful_accounts_turbo
"""

import uuid
import time
import json
from typing import Optional, Dict, Any, List
from loguru import logger

from models.account import Account
from clients.http_client import HTTPClient
from database.repositories.account_repository import AccountRepository
from config.constants import APIEndpoints, Timeouts, CartConstants
from exceptions.custom_exceptions import CartError
from services.token_refresh_service import TokenRefreshService


class CartService:
    """خدمة متخصصة في إدارة السلة - تستخدم successful_accounts_turbo"""

    # ثوابت التكوين
    MAX_RETRIES = 3
    BASE_RETRY_DELAY = 2

    def __init__(
        self,
        http_client: HTTPClient = None,
        account_repo: AccountRepository = None,
        token_service: TokenRefreshService = None
    ):
        self.http_client = http_client or HTTPClient(use_proxy=True)
        self.account_repo = account_repo or AccountRepository()
        self.token_service = token_service or TokenRefreshService(account_repo=self.account_repo)

        logger.info("🛒 CartService initialized")

    def get_accounts_with_address(self, limit: int = 10) -> List[Account]:
        """
        جلب الحسابات من successful_accounts_turbo التي لها عنوان
        """
        query = """
            SELECT * FROM successful_accounts_turbo 
            WHERE address_id IS NOT NULL AND address_id != ''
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
        
        logger.info(f"📊 Found {len(accounts)} accounts with addresses")
        return accounts

    def get_accounts_ready_for_cart(self, limit: int = 10) -> List[Account]:
        """
        جلب الحسابات الجاهزة لإنشاء سلة (لديها عنوان)
        """
        query = """
            SELECT * FROM successful_accounts_turbo 
            WHERE address_id IS NOT NULL AND address_id != ''
            AND (cart_id IS NULL OR cart_id = '')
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
        
        logger.info(f"📊 Found {len(accounts)} accounts ready for cart")
        return accounts

    def _clean_token(self, token: Optional[str]) -> Optional[str]:
        """
        تنظيف التوكن من أي تكرار لكلمة bearer
        """
        if not token:
            return None
        
        while token.startswith('bearer '):
            token = token[7:]
        
        return token

    def _get_headers(
        self,
        account: Account,
        segment_token: str = None,
    ) -> Dict[str, str]:
        """
        تجهيز الهيدرز لإنشاء السلة - مطابقة للريكويست الأصلي تماماً
        """
        
        clean_token = self._clean_token(account.access_token)
        
        headers = {
            # الهيدرز الأساسية
            "accept-encoding": "gzip",
            "accept-language": "en-US",
            "appbrand": "1",
            "authorization": f"bearer {clean_token}" if clean_token else "",
            "content-type": "application/json",
            "host": "api.talabat.com",
            "http2-enabled": "false",
            "tokentypekey": "jwt",
            "user-agent": account.user_agent ,
            
            # هيدرز Talabat المحددة
            "x-api-key": "BlDRiUUJVDrpBgcN",
            "x-app-version": "13.39.0",
            "x-country": "eg",
            "x-customer-id": account.customer_id ,
            "x-device-framework": "flutter",
            "x-device-id": account.x_device_id ,
            "x-device-source": "6",
            "x-device-version": "13.390",  # ثابت
            "x-marshmallow-version": "mm3",
            "x-perseusclientid": account.perseus_client_id ,
            "x-perseussessionid": getattr(account, 'perseus_session_id', ""),  # ثابت كما في الريكويست الأصلي
            "x-platform": "android",
            "x-segmenttoken": segment_token ,
            "x-tpro-deals-enabled": "true",
            "x-weightables-enabled": "true"
        }
        
        # إزالة أي هيدرز قيمتها None أو فارغة
        return {k: v for k, v in headers.items() if v}

    def _get_segment_token(self, account: Account) -> Optional[str]:
        """
        جلب توكن السجما - مع الإحداثيات الصحيحة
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
            "lat": "27.19681686537821",
            "lon": "33.8404430821538",
            "CountryCode": "EG",
            "areaId": "7401",
            "requestPath": "ccx",
            "reason": "path"
        }
        
        try:
            logger.info(f"📡 Getting segment token for cart...")
            response = self.http_client.get(
                APIEndpoints.SEGMENTS_TOKEN,
                headers=headers,
                params=params,
                timeout=Timeouts.SEGMENT_TOKEN
            )
            
            if response.status_code == 200:
                token = response.json().get('token')
                if token:
                    logger.success(f"✅ Got segment token")
                    return token
                    
            elif response.status_code == 401:
                logger.warning("⚠️ Token expired, refreshing...")
                updated = self.token_service.force_refresh_token(account)
                if updated:
                    account.access_token = updated.access_token
                    return self._get_segment_token(account)
            
            logger.error(f"❌ Failed to get segment token: {response.status_code}")
            return None
            
        except Exception as e:
            logger.error(f"❌ Error getting segment token: {e}")
            return None

    def create_cart(
        self,
        account: Account,
        vendor_id: str = "d2e279c8-e93f-4bbd-8896-50644fbeafc9",
        branch_id: str = "770726",
        chain_id: str = "701839",
        product_id: str = "909f0288-010c-4b4c-9899-84e67c9ad38b",  # المنتج الصحيح من الريكويست الأصلي
        quantity: int = 4
    ) -> Optional[str]:
        """
        إنشاء سلة جديدة - مطابق للريكويست الأصلي تماماً
        """
        logger.info(f"🛒 Creating cart for {account.email}")
        
        # التأكد من صحة التوكن
        account = self.token_service.ensure_valid_token(account)
        if not account:
            logger.error("❌ Account token invalid")
            return None

        # جلب توكن السجما
        segment_token = self._get_segment_token(account)
        if not segment_token:
            logger.error("❌ Failed to get segment token")
            return None

        # تجهيز الهيدرز
        headers = self._get_headers(account, segment_token)

        # الباي لود - مطابق للريكويست الأصلي تماماً
        payload = {
            "dh_vendor_id": vendor_id,
            "branch_id": branch_id,
            "chain_id": chain_id,
            "global_entity_id": "HF_EG",
            "items": [
                {
                    "product_id": product_id,
                    "quantity": quantity,
                    "increment_weight": None
                }
            ],
            "lat": 27.19681686537821,
            "lon": 33.8404430821538,
            "campaign_progress_required": True,
            "has_outstanding_payments": False
        }

        # طباعة الباي لود للتصحيح
        logger.info("=" * 70)
        logger.info("📦 CART PAYLOAD:")
        logger.info("=" * 70)
        logger.info(json.dumps(payload, indent=2, ensure_ascii=False))
        logger.info("=" * 70)

        # محاولات متعددة مع إعادة المحاولة
        for attempt in range(self.MAX_RETRIES):
            try:
                logger.info(f"📤 Sending cart request (attempt {attempt+1}/{self.MAX_RETRIES})")
                
                response = self.http_client.post(
                    APIEndpoints.CART,
                    json=payload,
                    headers=headers,
                    timeout=Timeouts.CART
                )

                logger.info(f"📥 Cart Response Status: {response.status_code}")
                
                # طباعة الرد للتصحيح
                if response.text:
                    logger.info(f"📥 Response Body: {response.text[:500]}")

                if response.status_code in [200, 201]:
                    data = response.json()
                    cart_id = data.get('id') or data.get('result', {}).get('id')
                    
                    if cart_id:
                        logger.success(f"✅ Cart created successfully: {cart_id}")
                        
                        # حفظ cart_id في قاعدة البيانات
                        try:
                            self.account_repo.update_account(
                                account.id,
                                {"cart_id": cart_id},
                                table="successful_accounts_turbo"
                            )
                            logger.info(f"💾 Cart ID saved to database for {account.email}")
                        except Exception as db_error:
                            logger.warning(f"⚠️ Failed to save cart_id to database: {db_error}")
                        
                        return cart_id
                    else:
                        logger.error("❌ No cart ID in response")
                        # طباعة الرد كاملاً للتصحيح
                        logger.error(f"Full response: {response.text}")
                        
                elif response.status_code == 401:
                    logger.warning("⚠️ Unauthorized, refreshing token...")
                    updated = self.token_service.force_refresh_token(account)
                    if updated:
                        account.access_token = updated.access_token
                        headers = self._get_headers(account, segment_token)
                        continue
                
                elif response.status_code == 400:
                    logger.error(f"❌ Bad request - Validation errors:")
                    try:
                        error_data = response.json()
                        if error_data.get('errors'):
                            for field, errors in error_data['errors'].items():
                                logger.error(f"   • {field}: {', '.join(errors)}")
                        else:
                            logger.error(f"   {response.text[:500]}")
                    except:
                        logger.error(f"   {response.text[:500]}")
                    
                    # لا نعيد المحاولة للخطأ 400
                    return None
                    
                elif response.status_code == 429:
                    logger.warning("⚠️ Rate limited, waiting 5s...")
                    time.sleep(5)
                    continue
                    
                else:
                    logger.error(f"❌ Cart creation failed: {response.status_code}")
                    logger.error(f"   Response: {response.text[:500]}")
                    
            except Exception as e:
                logger.error(f"❌ Error on attempt {attempt+1}: {e}")
            
            if attempt < self.MAX_RETRIES - 1:
                wait_time = self.BASE_RETRY_DELAY * (attempt + 1)
                logger.info(f"⏳ Waiting {wait_time}s before retry...")
                time.sleep(wait_time)
        
        logger.error("❌ All attempts failed to create cart")
        return None