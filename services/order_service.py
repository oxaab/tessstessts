"""
خدمة متخصصة في تنفيذ الطلبات النهائية فقط
تعتمد على الريكويست الأصلي: api.talabat.com/ccx/v1/checkout/{cart_id}/placeOrder
"""

import uuid
from typing import Optional, Dict, Any
from loguru import logger

from models.account import Account
from clients.http_client import HTTPClient
from database.repositories.account_repository import AccountRepository
from database.repositories.order_repository import OrderRepository
from config.constants import APIEndpoints
from exceptions.custom_exceptions import OrderPlacementError
from services.token_refresh_service import TokenRefreshService


class OrderService:
    """خدمة متخصصة في تنفيذ الطلبات النهائية - Order Placement Service"""

    def __init__(
        self,
        http_client: HTTPClient = None,
        account_repo: AccountRepository = None,
        order_repo: OrderRepository = None,
        token_service: TokenRefreshService = None
    ):
        self.http_client = http_client or HTTPClient(use_proxy=False)  # No proxy for final step
        self.account_repo = account_repo or AccountRepository()
        self.order_repo = order_repo or OrderRepository()
        self.token_service = token_service or TokenRefreshService(account_repo=self.account_repo)

        logger.info("💰 OrderService initialized")

    def _get_headers(
        self,
        account: Account,
        segment_token: str = None,
    ) -> Dict[str, str]:
        """تجهيز الهيدرز لتنفيذ الطلب - مطابقة للريكويست الأصلي"""
        headers = {
            "accept-encoding": "gzip",
            "accept-language": "en-US",
            "appbrand": "1",
            "authorization": f"bearer {account.access_token}",
            "content-type": "application/json",
            "host": "api.talabat.com",
            "http2-enabled": "false",
            "tokentypekey": "jwt",
            "user-agent": account.user_agent ,
            "x-app-version": "13.39.0",
            "x-country": "eg",
            "x-device-brand": account.brand,
            "x-device-framework": "flutter",
            "x-device-id": account.x_device_id ,
            "x-device-source": "6",
            "x-device-version": account.os_version or "13.390",
            "x-marshmallow-version": "mm3",
            "x-perseusclientid": account.perseus_client_id ,
            "x-perseussessionid": account.perseus_session_id ,
            "x-request-id": str(uuid.uuid4())
        }
        if segment_token:
            headers["x-segmenttoken"] = segment_token
        return headers

    def place_order(
        self,
        account: Account,
        cart_id: str,
        address_id: str,
        address_v2: Dict[str, Any],
        branch_id: str = "770726",
        vertical_id: int = 1
    ) -> bool:
        """
        تنفيذ الطلب النهائي - مطابق للريكويست الأصلي.
        """
        logger.info(f"💰 Placing order for {account.email}")
        account = self.token_service.ensure_valid_token(account)
        if not account:
            raise OrderPlacementError("Account token invalid")

        # جلب توكن سجما جديد (قد لا يكون ضرورياً لكن للاحتياط)
        segment_token = self._get_segment_token(account)
        headers = self._get_headers(account, segment_token)

        # الباي لود من الريكويست الأصلي
        payload = {
            "countryCode": "EG",
            "paymentMethod": 0,
            "addTPayMethod": 0,
            "binNumber": None,
            "allowDuplicateOrder": False,
            "riderTipAmount": None,
            "isCustomRiderTip": None,
            "saveRiderTipForLater": None,
            "proSubscribeChecked": False,
            "cardTokenId": None,
            "proPlanId": None,
            "isMigrated": True,
            "branchId": branch_id,
            "verticalId": vertical_id,
            "priorityLevel": "",
            "flow": None,
            "selectedAddressId": address_id,
            "addressV2": address_v2
        }

        url = APIEndpoints.PLACE_ORDER.format(cart_id=cart_id)

        try:
            response = self.http_client.post(
                url,
                json=payload,
                headers=headers,
                timeout=30
            )
            logger.info(f"📥 Order Response: {response.status_code}")

            if response.status_code in [200, 201, 204]:
                logger.success(f"✅ Order placed successfully for {account.email}")
                # حفظ النتيجة في قاعدة البيانات
                self.order_repo.finalize_order(account, response.status_code, response.text)
                return True
            else:
                logger.error(f"❌ Order failed: {response.status_code} - {response.text[:200]}")
                self.order_repo.finalize_order(account, response.status_code, response.text)
                return False
        except Exception as e:
            logger.error(f"❌ Error placing order: {e}")
            self.order_repo.finalize_order(account, 0, str(e))
            return False

    def _get_segment_token(self, account: Account) -> Optional[str]:
        """جلب توكن سجما بسيط (يمكن استخدامه من الخدمات الأخرى)"""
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
                return response.json().get('token')
            return None
        except Exception:
            return None