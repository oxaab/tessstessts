"""
الاستثناءات المخصصة للتطبيق
"""

class TalabatBaseException(Exception):
    """الاستثناء الأساسي للتطبيق"""
    pass

class ConfigError(TalabatBaseException):
    """خطأ في الإعدادات"""
    pass

class DatabaseError(TalabatBaseException):
    """خطأ في قاعدة البيانات"""
    pass

class HTTPRequestError(TalabatBaseException):
    """خطأ في طلب HTTP"""
    pass

class ProxyError(TalabatBaseException):
    """خطأ في البروكسي"""
    pass

class AccountCreationError(TalabatBaseException):
    """خطأ في إنشاء الحساب"""
    pass

class VoucherCheckError(TalabatBaseException):
    """خطأ في فحص القسيمة"""
    pass

class OrderPlacementError(TalabatBaseException):
    """خطأ في تنفيذ الطلب"""
    pass

class CaptchaError(TalabatBaseException):
    """خطأ في جلب الكابتشا"""
    pass

class ActivationError(TalabatBaseException):
    """خطأ في تفعيل رقم الهاتف"""
    pass

class TokenRefreshError(TalabatBaseException):
    """خطأ في تحديث التوكن"""
    pass

class AddressError(TalabatBaseException):
    """خطأ في إضافة العنوان"""
    pass

class CartError(TalabatBaseException):
    """خطأ في إنشاء السلة"""
    pass

# ✅ الاستثناء الجديد المطلوب
class VoucherApplyError(TalabatBaseException):
    """خطأ في تطبيق القسيمة على السلة"""
    pass