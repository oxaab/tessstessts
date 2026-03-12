"""
عميل FloppyData API للتعامل مع البروكسيات بشكل ديناميكي
"""

import requests
from typing import List, Dict, Optional, Any
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential
import base64
import random

from config.settings import settings
from exceptions.custom_exceptions import ProxyError


class FloppyDataClient:
    """
    عميل متكامل للتعامل مع FloppyData API
    يدعم: جلب البروكسيات، إنشاء Proxy Pools، اختبار الاتصال
    """
    
    def __init__(self, api_key: str = None):
        """
        تهيئة العميل مع مفتاح API
        
        Args:
            api_key: مفتاح API الخاص بحساب FloppyData
        """
        self.api_key = api_key or "J94xyQ57_TTw3KY7y7TCorDXaq-wuMrg"  # المفتاح الذي أعطيته
        self.base_url = "https://api.floppydata.com/v1"
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": settings.USER_AGENT
        })
        
        # تخزين البروكسيات النشطة
        self.active_proxies: List[Dict[str, Any]] = []
        self.current_pool_id: Optional[str] = None
        
        logger.info("🚀 FloppyData Client initialized")
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10)
    )
    def _make_request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """
        إرسال طلبات API مع إعادة المحاولة
        
        Args:
            method: GET, POST, PUT, DELETE
            endpoint: نقطة النهاية
            **kwargs: معاملات إضافية للطلب
        
        Returns:
            استجابة JSON
        
        Raises:
            ProxyError: عند فشل الطلب
        """
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        
        try:
            response = self.session.request(method, url, **kwargs)
            
            if response.status_code == 401:
                raise ProxyError("❌ Invalid API key or unauthorized")
            elif response.status_code == 429:
                raise ProxyError("⚠️ Rate limit exceeded. Please wait...")
            elif response.status_code >= 500:
                raise ProxyError(f"🔧 FloppyData server error: {response.status_code}")
            
            response.raise_for_status()
            
            # FloppyData API تعيد JSON عادة
            return response.json()
            
        except requests.exceptions.RequestException as e:
            logger.error(f"❌ API request failed: {e}")
            raise ProxyError(f"FloppyData API error: {e}")
    
    # ==========================================
    # إدارة Proxy Pools
    # ==========================================
    
    def list_proxy_pools(self) -> List[Dict[str, Any]]:
        """
        جلب جميع Proxy Pools المتاحة
        
        Returns:
            قائمة بالـ Proxy Pools
        """
        try:
            result = self._make_request('GET', 'proxy-pools')
            pools = result.get('data', [])
            logger.info(f"📦 Found {len(pools)} proxy pools")
            return pools
        except Exception as e:
            logger.error(f"❌ Failed to list proxy pools: {e}")
            return []
    
    def create_proxy_pool(
        self,
        name: str,
        proxy_type: str = "residential",  # residential, mobile, datacenter
        country: str = "EG",  # مصر
        protocol: str = "http",  # http, https, socks5
        size: int = 10,
        rotation: str = "sticky",  # sticky, rotating, session
        session_duration: int = 300  # 5 دقائق للـ session
    ) -> Optional[str]:
        """
        إنشاء Proxy Pool جديد
        
        Args:
            name: اسم الـ pool
            proxy_type: نوع البروكسي
            country: رمز الدولة
            protocol: البروتوكول
            size: عدد البروكسيات
            rotation: نوع التدوير
            session_duration: مدة الجلسة بالثواني
        
        Returns:
            ID الـ pool الجديد أو None
        """
        payload = {
            "name": name,
            "type": proxy_type,
            "country": country,
            "protocol": protocol,
            "size": size,
            "rotation": rotation,
            "session_duration": session_duration
        }
        
        try:
            result = self._make_request('POST', 'proxy-pools', json=payload)
            pool_id = result.get('id')
            logger.success(f"✅ Created proxy pool: {name} (ID: {pool_id})")
            return pool_id
        except Exception as e:
            logger.error(f"❌ Failed to create proxy pool: {e}")
            return None
    
    def get_proxy_pool(self, pool_id: str) -> Optional[Dict[str, Any]]:
        """
        جلب تفاصيل Proxy Pool
        
        Args:
            pool_id: معرف الـ pool
        
        Returns:
            تفاصيل الـ pool
        """
        try:
            result = self._make_request('GET', f'proxy-pools/{pool_id}')
            return result.get('data')
        except Exception as e:
            logger.error(f"❌ Failed to get proxy pool {pool_id}: {e}")
            return None
    
    # ==========================================
    # إدارة البروكسيات
    # ==========================================
    
    def fetch_proxies(
        self,
        pool_id: Optional[str] = None,
        country: str = "EG",
        count: int = 20,
        protocol: str = "http"
    ) -> List[Dict[str, Any]]:
        """
        جلب بروكسيات جديدة من FloppyData
        
        Args:
            pool_id: ID الـ pool (إذا كان موجوداً)
            country: رمز الدولة
            count: عدد البروكسيات المطلوبة
            protocol: البروتوكول المطلوب
        
        Returns:
            قائمة البروكسيات
        """
        params = {
            "country": country,
            "count": count,
            "protocol": protocol
        }
        
        if pool_id:
            params['pool_id'] = pool_id
        
        try:
            result = self._make_request('GET', 'proxies', params=params)
            proxies = result.get('data', [])
            
            # تحويل البروكسيات إلى الصيغة المناسبة
            formatted_proxies = []
            for proxy in proxies:
                formatted = self._format_proxy(proxy)
                if formatted:
                    formatted_proxies.append(formatted)
            
            self.active_proxies.extend(formatted_proxies)
            logger.info(f"📡 Fetched {len(formatted_proxies)} proxies from FloppyData")
            
            return formatted_proxies
            
        except Exception as e:
            logger.error(f"❌ Failed to fetch proxies: {e}")
            return []
    
    def _format_proxy(self, proxy_data: Dict[str, Any]) -> Optional[Dict[str, str]]:
        """
        تنسيق بيانات البروكسي للاستخدام مع requests
        
        Args:
            proxy_data: بيانات البروكسي من API
        
        Returns:
            قاموس البروكسي المهيأ للاستخدام
        """
        try:
            host = proxy_data.get('host')
            port = proxy_data.get('port')
            username = proxy_data.get('username')
            password = proxy_data.get('password')
            protocol = proxy_data.get('protocol', 'http')
            
            if not all([host, port]):
                return None
            
            # بناء URL البروكسي مع المصادقة
            if username and password:
                proxy_url = f"{protocol}://{username}:{password}@{host}:{port}"
            else:
                proxy_url = f"{protocol}://{host}:{port}"
            
            # إرجاع البروكسي بالصيغة المطلوبة لـ requests
            return {
                "http": proxy_url,
                "https": proxy_url,
                "host": host,
                "port": port,
                "username": username,
                "password": password,
                "protocol": protocol,
                "country": proxy_data.get('country'),
                "city": proxy_data.get('city'),
                "raw_data": proxy_data  # حفظ البيانات الخام للرجوع إليها
            }
            
        except Exception as e:
            logger.debug(f"Failed to format proxy: {e}")
            return None
    
    def rotate_proxy(self, proxy: Dict[str, str]) -> Optional[Dict[str, str]]:
        """
        تدوير بروكسي (الحصول على بروكسي جديد بدلاً من الحالي)
        
        Args:
            proxy: البروكسي الحالي
        
        Returns:
            بروكسي جديد
        """
        try:
            # نطلب بروكسي جديد من نفس الدولة
            country = proxy.get('country', 'EG')
            new_proxies = self.fetch_proxies(country=country, count=1)
            
            if new_proxies:
                logger.info(f"🔄 Rotated proxy from {proxy.get('host')} to {new_proxies[0].get('host')}")
                return new_proxies[0]
            
            return None
            
        except Exception as e:
            logger.error(f"❌ Proxy rotation failed: {e}")
            return None
    
    # ==========================================
    # إدارة الجلسات
    # ==========================================
    
    def create_session(self, proxy_id: Optional[str] = None) -> Dict[str, Any]:
        """
        إنشاء جلسة جديدة (Session) مع بروكسي محدد
        
        Args:
            proxy_id: ID البروكسي المطلوب (اختياري)
        
        Returns:
            بيانات الجلسة
        """
        payload = {}
        if proxy_id:
            payload['proxy_id'] = proxy_id
        
        try:
            result = self._make_request('POST', 'sessions', json=payload)
            logger.info(f"🔐 Created new session: {result.get('id')}")
            return result.get('data', {})
        except Exception as e:
            logger.error(f"❌ Failed to create session: {e}")
            return {}
    
    def end_session(self, session_id: str) -> bool:
        """
        إنهاء جلسة
        
        Args:
            session_id: ID الجلسة
        
        Returns:
            نجاح العملية
        """
        try:
            self._make_request('DELETE', f'sessions/{session_id}')
            logger.info(f"🔒 Ended session: {session_id}")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to end session: {e}")
            return False
    
    # ==========================================
    # إحصائيات وتحليلات
    # ==========================================
    
    def get_usage_stats(self) -> Dict[str, Any]:
        """
        إحصائيات استخدام API
        
        Returns:
            إحصائيات الاستخدام
        """
        try:
            result = self._make_request('GET', 'stats/usage')
            stats = result.get('data', {})
            logger.info(f"📊 API Usage: {stats.get('requests_today', 0)} requests today")
            return stats
        except Exception as e:
            logger.error(f"❌ Failed to get usage stats: {e}")
            return {}
    
    def check_proxy_health(self, proxy: Dict[str, str]) -> bool:
        """
        التحقق من صحة بروكسي
        
        Args:
            proxy: البروكسي المراد فحصه
        
        Returns:
            True إذا كان يعمل
        """
        try:
            test_url = settings.PROXY_TEST_URL
            proxy_dict = {
                "http": proxy['http'],
                "https": proxy['https']
            }
            
            response = requests.get(
                test_url,
                proxies=proxy_dict,
                timeout=settings.PROXY_TEST_TIMEOUT,
                headers={"user-agent": settings.USER_AGENT}
            )
            
            return response.status_code == 200
            
        except Exception as e:
            logger.debug(f"Proxy health check failed: {e}")
            return False
    
    def get_random_proxy(self, refresh: bool = False) -> Optional[Dict[str, str]]:
        """
        الحصول على بروكسي عشوائي من القائمة النشطة
        
        Args:
            refresh: تحديث القائمة إذا كانت فارغة
        
        Returns:
            بروكسي عشوائي
        """
        if not self.active_proxies and refresh:
            # جلب بروكسيات جديدة إذا كانت القائمة فارغة
            self.active_proxies = self.fetch_proxies(count=20)
        
        if not self.active_proxies:
            logger.warning("⚠️ No active proxies available")
            return None
        
        return random.choice(self.active_proxies)
    
    def get_working_proxy(self, max_attempts: int = 5) -> Optional[Dict[str, str]]:
        """
        الحصول على بروكسي يعمل مع اختباره
        
        Args:
            max_attempts: عدد المحاولات القصوى
        
        Returns:
            بروكسي يعمل
        """
        for attempt in range(max_attempts):
            proxy = self.get_random_proxy(refresh=(attempt == 0))
            
            if not proxy:
                continue
            
            if self.check_proxy_health(proxy):
                logger.info(f"✅ Found working proxy after {attempt + 1} attempts")
                return proxy
            
            logger.debug(f"🔄 Proxy {proxy.get('host')} failed, trying another...")
        
        logger.warning("⚠️ No working proxy found after maximum attempts")
        return self.get_random_proxy()  # آخر بروكسي متاح