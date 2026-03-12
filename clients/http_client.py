"""
عميل HTTP متطور - مع Timeouts قوية وآلية إعادة محاولة ذكية
"""

import requests
from typing import Optional, Dict, Any, Union
from loguru import logger
from tenacity import (
    retry, stop_after_attempt, wait_exponential,
    retry_if_exception_type, before_sleep_log, RetryError
)
import time
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config.settings import settings
from clients.proxy_manager import ProxyManager
from exceptions.custom_exceptions import HTTPRequestError


class HTTPClient:
    """
    عميل HTTP متطور مع:
    - Timeouts قوية
    - إعادة محاولة ذكية
    - كشف الطلبات المعلقة
    - تجنب التجميد
    """
    
    def __init__(
        self,
        use_proxy: bool = True,
        use_floppydata: bool = False,
        proxy_manager: Optional[ProxyManager] = None,
        timeout: int = 30,
        max_retries: int = 3
    ):
        self.use_proxy = use_proxy
        self.timeout = timeout
        self.max_retries = max_retries
        
        # إعداد الجلسة مع استراتيجية Retry قوية
        self.session = requests.Session()
        
        # إعداد Retry strategy لـ urllib3
        retry_strategy = Retry(
            total=max_retries,
            backoff_factor=1,  # 1, 2, 4, 8 ثواني
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "POST", "PUT", "DELETE"],
            raise_on_status=False
        )
        
        # إعداد adapter مع timeout
        adapter = HTTPAdapter(
            max_retries=retry_strategy,
            pool_connections=10,
            pool_maxsize=20
        )
        
        self.session.mount('http://', adapter)
        self.session.mount('https://', adapter)
        
        self._set_default_headers()
        
        # تهيئة مدير البروكسيات
        if proxy_manager:
            self.proxy_manager = proxy_manager
        elif use_proxy:
            self.proxy_manager = ProxyManager(use_floppydata=use_floppydata)
        else:
            self.proxy_manager = None
        
        # إحصائيات
        self.stats = {
            "total_requests": 0,
            "successful": 0,
            "failed": 0,
            "timeouts": 0,
            "retried": 0
        }
        
        logger.info(f"🚀 HTTP Client initialized (timeout={timeout}s, max_retries={max_retries})")
    
    def _set_default_headers(self):
        """تعيين الهيدرز الافتراضية"""
        self.session.headers.update({
            "user-agent": settings.USER_AGENT,
            "accept-encoding": "gzip",
            "accept-language": "en-US",
            "connection": "keep-alive"
        })
    
    def _get_proxies(self) -> Dict[str, str]:
        """الحصول على بروكسي مناسب مع timeout سريع للاختبار"""
        if not self.use_proxy or not self.proxy_manager:
            return {}
        
        # استخدام proxy مع timeout قصير للاختبار
        proxy = self.proxy_manager.get_proxy(require_working=True)
        if proxy:
            return {
                "http": proxy["http"],
                "https": proxy["https"]
            }
        
        return {}
    
    def _handle_response(self, response: requests.Response, proxy_used: Dict[str, str] = None):
        """معالجة الاستجابة وتحديث الإحصائيات"""
        self.stats["total_requests"] += 1
        
        if response.status_code < 400:
            self.stats["successful"] += 1
        else:
            self.stats["failed"] += 1
    
    def request_with_timeout(self, method: str, url: str, **kwargs) -> Optional[requests.Response]:
        """
        إرسال طلب مع مراقبة timeout ومنع التجميد
        
        Returns:
            الاستجابة أو None إذا فشل
        """
        # تعيين timeout صارم
        kwargs.setdefault('timeout', (10, 30))  # (connect timeout, read timeout)
        
        # إضافة proxy
        proxy_used = None
        if self.use_proxy:
            proxies = self._get_proxies()
            if proxies:
                kwargs['proxies'] = proxies
                proxy_used = proxies
        
        try:
            # استخدام مع مدير timeout
            with self.session.request(method, url, **kwargs) as response:
                self._handle_response(response, proxy_used)
                return response
                
        except requests.exceptions.Timeout as e:
            self.stats["timeouts"] += 1
            self.stats["failed"] += 1
            logger.warning(f"⏰ Timeout for {url}: {e}")
            return None
            
        except requests.exceptions.ConnectionError as e:
            self.stats["failed"] += 1
            logger.warning(f"🔌 Connection error for {url}: {e}")
            return None
            
        except requests.exceptions.RequestException as e:
            self.stats["failed"] += 1
            logger.warning(f"❌ Request failed for {url}: {e}")
            return None
    
    def request(
        self,
        method: str,
        url: str,
        retry_on_fail: bool = True,
        **kwargs
    ) -> requests.Response:
        """
        إرسال طلب مع إعادة محاولة ذكية
        
        Raises:
            HTTPRequestError: إذا فشل الطلب بعد كل المحاولات
        """
        max_attempts = self.max_retries if retry_on_fail else 1
        last_error = None
        
        for attempt in range(1, max_attempts + 1):
            try:
                logger.debug(f"📤 {method} {url} (attempt {attempt}/{max_attempts})")
                
                response = self.request_with_timeout(method, url, **kwargs)
                
                if response is not None:
                    # نجاح
                    if attempt > 1:
                        self.stats["retried"] += 1
                    return response
                
                # فشل ولكن سنعيد المحاولة
                if attempt < max_attempts:
                    wait_time = 2 ** attempt  # 2, 4, 8 ثواني
                    logger.info(f"🔄 Retrying in {wait_time}s... (attempt {attempt + 1}/{max_attempts})")
                    time.sleep(wait_time)
                    
                    # تغيير proxy إذا كنا نستخدم واحد
                    if self.use_proxy and self.proxy_manager:
                        old_proxy = kwargs.get('proxies', {})
                        if old_proxy:
                            logger.debug("🔄 Rotating proxy for retry")
                            kwargs['proxies'] = self._get_proxies()
                
            except Exception as e:
                last_error = e
                logger.error(f"❌ Attempt {attempt} failed: {e}")
                
                if attempt < max_attempts:
                    time.sleep(2 ** attempt)
        
        # فشلت كل المحاولات
        error_msg = f"Request to {url} failed after {max_attempts} attempts"
        if last_error:
            error_msg += f": {last_error}"
        
        raise HTTPRequestError(error_msg)
    
    def get(self, url: str, **kwargs) -> requests.Response:
        """إرسال طلب GET"""
        return self.request('GET', url, **kwargs)
    
    def post(self, url: str, **kwargs) -> requests.Response:
        """إرسال طلب POST"""
        return self.request('POST', url, **kwargs)
    
    def put(self, url: str, **kwargs) -> requests.Response:
        """إرسال طلب PUT"""
        return self.request('PUT', url, **kwargs)
    
    def get_stats(self) -> Dict[str, Any]:
        """الحصول على إحصائيات العميل"""
        stats = self.stats.copy()
        if self.proxy_manager:
            stats['proxy_stats'] = self.proxy_manager.get_stats()
        
        stats['success_rate'] = (stats['successful'] / max(stats['total_requests'], 1)) * 100
        
        return stats