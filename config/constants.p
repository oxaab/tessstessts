"""
الثوابت العامة للتطبيق
"""

class DatabaseTables:
    """أسماء جداول قاعدة البيانات"""
    ACCOUNTS = "accounts_turbo"
    SUCCESSFUL_ACCOUNTS = "successful_accounts_turbo"
    FAILED_ACCOUNTS = "failed_accounts_turbo"
    COMPLETED_ORDERS = "completed_orders"
    FAILED_ORDERS = "failed_orders"

class APIEndpoints:
    """نقاط نهاية API"""
    SEGMENTS_TOKEN = "https://api.talabat.com/segments-token/api/v1/generate"
    REGISTRATION = "https://api.talabat.com/customers/v1/registration"
    REDEEM_VOUCHER = "https://loyalty.talabat.com/api/v3/me/promo-codes/redeem"
    CART = "https://api.talabat.com/grocery/v2/cart"
    DUMMY_CART = "https://api.talabat.com/cart/v2"
    APPLY_VOUCHER = "https://api.talabat.com/cart/v1/{cart_id}/applyVoucher/{voucher_id}"
    OTP_REQUEST = "https://api.talabat.com/customers/v1/EG/mobile-verification/otp-request"
    OTP_VALIDATE = "https://api.talabat.com/customers/v1/EG/mobile-verification/otp-validation"
    ADDRESS = "https://userlocation.talabat.com/api/v2/user/addresses"
    PLACE_ORDER = "https://api.talabat.com/ccx/v1/checkout/{cart_id}/placeOrder"
    CAPTCHA = "https://twinspr.shop/captcha/?ajax=1&type=signup"

class HTTPStatusCodes:
    """رموز حالة HTTP"""
    SUCCESS = [200, 201, 204]
    CLIENT_ERROR = [400, 401, 403, 404]
    SERVER_ERROR = [500, 502, 503, 504]

# تم إزالة VoucherStatus تماماً - استخدم النصوص مباشرة