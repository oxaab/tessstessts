from enum import Enum

class DatabaseTables:
    """أسماء جداول قاعدة البيانات"""
    ACCOUNTS = "accounts_turbo"
    SUCCESSFUL_ACCOUNTS = "successful_accounts_turbo"
    FAILED_ACCOUNTS = "failed_accounts_turbo"
    COMPLETED_ORDERS = "completed_orders"
    FAILED_ORDERS = "failed_orders"
    ADDRESSES = "account_addresses"  # 👈 جدول العناوين الجديد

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
    ADDRESS = "https://userlocation.talabat.com/api/v2/user/addresses"  # 👈 ثابت العنوان (موجود)
    PLACE_ORDER = "https://api.talabat.com/ccx/v1/checkout/{cart_id}/placeOrder"  # 👈 ثابت الطلب (موجود)
    CAPTCHA = "https://twinspr.shop/captcha/?ajax=1&type=signup"
    TOKEN_REFRESH = "https://talabat.dh-auth.io/api/v5/oauth2/token"  # 👈 ثابت تحديث التوكن الجديد

class HTTPStatusCodes:
    """رموز حالة HTTP"""
    SUCCESS = [200, 201, 204]
    CLIENT_ERROR = [400, 401, 403, 404]
    SERVER_ERROR = [500, 502, 503, 504]

class VoucherStatus(str, Enum):
    """حالات القسيمة"""
    PENDING = "لم يتم التجربة بعد"
    SUCCESS = "صالحة"
    FAILED = "مرفوضة"
    ERROR = "خطأ في الفحص"

class OrderStatus(str, Enum):
    """حالات الطلب"""
    PENDING = "قيد الانتظار"
    COMPLETED = "مكتمل"
    FAILED = "فشل"
    CANCELLED = "ملغي"

# 👇 الإضافات الجديدة فقط

class AddressType(int, Enum):
    """أنواع العناوين"""
    HOME = 1
    WORK = 2
    OTHER = 3

class PaymentMethod(int, Enum):
    """طرق الدفع"""
    CASH = 0
    CARD = 1
    WALLET = 2

class Country(int, Enum):
    """الدول"""
    EGYPT = 9
    UAE = 1
    KUWAIT = 2
    QATAR = 3
    BAHRAIN = 4
    OMAN = 5
    JORDAN = 6
    IRAQ = 7
    SAUDI = 8

class MobileCountryCode(str, Enum):
    """أكواد الدول للهاتف"""
    EGYPT = "20"
    UAE = "971"
    SAUDI = "966"
    KUWAIT = "965"

class Channel(str, Enum):
    """قنوات إرسال OTP"""
    SMS = "sms"
    CALL = "call"
    WHATSAPP = "whatsapp"

class CartConstants:
    """ثوابت السلة"""
    VENDOR_ID = "d2e279c8-e93f-4bbd-8896-50644fbeafc9"
    BRANCH_ID = "770726"
    CHAIN_ID = "701839"
    PRODUCT_ID = "909f0288-010c-4b4c-9899-84e67c9ad38b"
    DEFAULT_QUANTITY = 4
    API_KEY = "BlDRiUUJVDrpBgcN"

class AddressConstants:
    """ثوابت العنوان الافتراضي"""
    DEFAULT_LAT = 27.19681686537821
    DEFAULT_LON = 33.8404430821538
    DEFAULT_AREA_ID = 7401
    DEFAULT_STREET = "منتزة"
    DEFAULT_BUILDING = "hi"
    DEFAULT_FLOOR = "11"
    DEFAULT_SUITE = "12"
    DEFAULT_COUNTRY_CODE = "+20"
    DEFAULT_COUNTRY = 9

class OrderConstants:
    """ثوابت الطلب"""
    DEFAULT_BRANCH_ID = "770726"
    DEFAULT_VERTICAL_ID = 1
    DEFAULT_PAYMENT_METHOD = 0

class CaptchaConstants:
    """ثوابت الكابتشا"""
    HASHKEY = "728d3c947a3f8a49f3324af14b933cdf22b81eee4ffaa13a83e36a205b89b168"
    INCOGNIA_TOKEN = "p6P1XcGqa0jDTFtC9GjdjG1RGYeH36GNMA8m1rCLmAphW2QB3-T6ulQnbf5gNG5Gosnp0zRMJ7n_U-5PLfBo6LjP1UzGlyzw9vqktawL_-h_jRYf_1NcdzHelDvPTkw2ItUqVFVCBPp4L5L60isAbg"

class AppVersions:
    """إصدارات التطبيق"""
    ANDROID = "13.39.0"
    DEVICE_VERSION = "13.390"

class Timeouts:
    """قيم timeout للطلبات"""
    SHORT = 7
    MEDIUM = 15
    LONG = 20
    EXTRA_LONG = 30
    CAPTCHA = 10
    REGISTRATION = 10
    OTP = 20
    CART = 20
    ADDRESS = 20
    ORDER = 30
    SEGMENT_TOKEN = 15

class TokenConfig:
    """إعدادات التوكن"""
    REFRESH_THRESHOLD_HOURS = 8
    REFRESH_THRESHOLD_SECONDS = 28800
    PERSEUS_UPDATE_INTERVAL = 1800