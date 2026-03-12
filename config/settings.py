import os
from dotenv import load_dotenv
from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional

load_dotenv()

class Settings(BaseSettings):
    """إعدادات التطبيق المركزية - مأخوذة من السكريبت القديم"""
    
    # ==========================================
    # Database - من إعدادات قاعدة البيانات القديمة
    # ==========================================
    DB_HOST: str = Field(default=os.getenv("DB_HOST", "srv1340.hstgr.io"))
    DB_NAME: str = Field(default=os.getenv("DB_NAME", "u978323688_script"))
    DB_USER: str = Field(default=os.getenv("DB_USER", "u978323688_script"))
    DB_PASSWORD: str = Field(default=os.getenv("DB_PASSWORD", "N;vGJ&p6"))
    DB_PORT: int = Field(default=int(os.getenv("DB_PORT", "3306")))
    
    # ==========================================
    # Braze - من انشاء حساب.py
    # ==========================================
    BRAZE_API_KEY: str = Field(default=os.getenv("BRAZE_API_KEY", "f880a0a8-df23-4a78-80ee-096cfd56ea67"))
    BRAZE_ENDPOINT: str = Field(default=os.getenv("BRAZE_ENDPOINT", "https://sdk.iad-01.braze.com/api/v3/data"))
    
    # ==========================================
    # FloppyData API - إعدادات جديدة 🚀
    # ==========================================
    FLOPPYDATA_API_KEY: str = Field(default=os.getenv("FLOPPYDATA_API_KEY", "J94xyQ57_TTw3KY7y7TCorDXaq-wuMrg"))
    FLOPPYDATA_API_URL: str = Field(default=os.getenv("FLOPPYDATA_API_URL", "https://api.floppydata.com/v1"))
    FLOPPYDATA_ENABLED: bool = Field(default=os.getenv("FLOPPYDATA_ENABLED", "false").lower() == "true")
    FLOPPYDATA_DEFAULT_COUNTRY: str = Field(default=os.getenv("FLOPPYDATA_DEFAULT_COUNTRY", "EG"))
    FLOPPYDATA_PROXY_TYPE: str = Field(default=os.getenv("FLOPPYDATA_PROXY_TYPE", "residential"))  # residential, mobile, datacenter
    FLOPPYDATA_PROXY_COUNT: int = Field(default=int(os.getenv("FLOPPYDATA_PROXY_COUNT", "30")))
    
    # ==========================================
    # Proxy - من ملفات البروكسي التقليدية
    # ==========================================
    PROXY_FILE_PATH: str = Field(default=os.getenv("PROXY_FILE_PATH", "p.txt"))
    PROXY_TEST_URL: str = Field(default=os.getenv("PROXY_TEST_URL", 
        "https://api.talabat.com/segments-token/api/v1/generate?lat=30.0&lon=31.2&CountryCode=EG&areaId=7401&requestPath=ccx&reason=path"))
    PROXY_TEST_TIMEOUT: int = Field(default=int(os.getenv("PROXY_TEST_TIMEOUT", "5")))
    PROXY_REFRESH_INTERVAL: int = Field(default=int(os.getenv("PROXY_REFRESH_INTERVAL", "300")))  # 5 دقائق
    
    # ==========================================
    # API Defaults - من جميع الملفات
    # ==========================================
    DEFAULT_TIMEOUT: int = Field(default=int(os.getenv("DEFAULT_TIMEOUT", "20")))
    LONG_TIMEOUT: int = Field(default=int(os.getenv("LONG_TIMEOUT", "30")))
    SHORT_TIMEOUT: int = Field(default=int(os.getenv("SHORT_TIMEOUT", "7")))
    
    USER_AGENT: str = Field(default=os.getenv("USER_AGENT", "Dart/3.8 (dart:io)"))
    APP_VERSION: str = Field(default=os.getenv("APP_VERSION", "13.39.0"))
    
    # ==========================================
    # Device و IDs - من انشاء حساب.py
    # ==========================================
    DEVICE_OS_VERSIONS: list = Field(default=["29", "30", "31", "32", "33"])
    DEVICE_BRANDS: dict = Field(default={
        "samsung": ["SM-G998B", "SM-A525F", "SM-A125F", "SM-M315F"],
        "xiaomi": ["M2101K6G", "2201117TG", "M2010J19SG"],
        "oppo": ["CPH2207", "CPH2211", "CPH2091"],
        "vivo": ["V2029", "V2045", "V2111"],
        "realme": ["RMX3081", "RMX3388", "RMX3363"]
    })
    
    # ==========================================
    # ثوابت الكابتشا - من انشاء حساب.py
    # ==========================================
    CAPTCHA_HASHKEY: str = Field(default=os.getenv("CAPTCHA_HASHKEY", 
        "728d3c947a3f8a49f3324af14b933cdf22b81eee4ffaa13a83e36a205b89b168"))
    INCOGNIA_TOKEN: str = Field(default=os.getenv("INCOGNIA_TOKEN", 
        "p6P1XcGqa0jDTFtC9GjdjG1RGYeH36GNMA8m1rCLmAphW2QB3-T6ulQnbf5gNG5Gosnp0zRMJ7n_U-5PLfBo6LjP1UzGlyzw9vqktawL_-h_jRYf_1NcdzHelDvPTkw2ItUqVFVCBPp4L5L60isAbg"))
    
    # ==========================================
    # إعدادات الطلبات والمنتجات - من تنفيذ الطلب .py
    # ==========================================
    DEFAULT_LAT: float = Field(default=27.19681686537821,)
    DEFAULT_LON: float = Field(default=33.8404430821538)
    DEFAULT_AREA_ID: int = Field(default=7401)
    
    VENDOR_ID: str = Field(default="d2e279c8-e93f-4bbd-8896-50644fbeafc9")
    BRANCH_ID: str = Field(default="770726")
    CHAIN_ID: str = Field(default="701839")
    PRODUCT_ID: str = Field(default="909f0288-010c-4b4c-9899-84e67c9ad38b")
    
    ADDRESS_AREA_ID: int = Field(default=7753)
    ADDRESS_STREET: str = Field(default="Zoukak Ibn Al Teban")
    ADDRESS_BUILDING: str = Field(default="12")
    ADDRESS_FLOOR: str = Field(default="4")
    
    # ==========================================
    # إعدادات الـ Retry
    # ==========================================
    MAX_RETRIES: int = Field(default=5)
    RETRY_DELAY: float = Field(default=1.0)
    
    # ==========================================
    # Logging
    # ==========================================
    LOG_LEVEL: str = Field(default=os.getenv("LOG_LEVEL", "INFO"))
    LOG_FILE: str = Field(default=os.getenv("LOG_FILE", "talabat.log"))
    
    class Config:
        case_sensitive = False
        env_file = ".env"
        env_file_encoding = 'utf-8'

# إنشاء كائن الإعدادات العالمي
settings = Settings()

# للتحقق من الإعدادات
def validate_settings():
    """التحقق من صحة الإعدادات الأساسية"""
    required_fields = [
        ('DB_HOST', settings.DB_HOST),
        ('DB_NAME', settings.DB_NAME),
        ('DB_USER', settings.DB_USER),
        ('DB_PASSWORD', settings.DB_PASSWORD),
    ]
    
    # التحقق من FloppyData API
    if settings.FLOPPYDATA_ENABLED:
        if not settings.FLOPPYDATA_API_KEY:
            print("⚠️ Warning: FloppyData enabled but API key is missing")
    
    missing = [field for field, value in required_fields if not value]
    if missing:
        raise ValueError(f"Missing required settings: {', '.join(missing)}")
    
    return True

# التحقق عند الاستيراد
try:
    validate_settings()
    print(f"✅ Settings loaded successfully")
    print(f"🚀 FloppyData: {'Enabled' if settings.FLOPPYDATA_ENABLED else 'Disabled'}")
except ValueError as e:
    print(f"⚠️ Warning: {e}")