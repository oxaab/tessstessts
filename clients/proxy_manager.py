"""
مدير البروكسيات المتطور - يدعم FloppyData API والبروكسيات التقليدية
"""

import random
from typing import List, Dict, Optional
from pathlib import Path
from loguru import logger
import threading
import requests

from config.settings import settings


class ProxyManager:
    """
    مدير البروكسيات المتقدم
    - يدعم ملفات البروكسيات التقليدية
    - تدوير ذكي للبروكسيات
    - تجمع البروكسيات النشطة
    """
    
    def __init__(
        self,
        use_floppydata: bool = False,  # معطل افتراضياً
        api_key: str = None,
        proxy_file: str = None
    ):
        """
        تهيئة مدير البروكسيات
        
        Args:
            use_floppydata: استخدام FloppyData API (معطل)
            api_key: مفتاح API لـ FloppyData
            proxy_file: ملف البروكسيات التقليدي
        """
        self.use_floppydata = False  # إجبار التعطيل
        self.proxy_file = proxy_file or settings.PROXY_FILE_PATH
        
        # قوائم البروكسيات
        self.proxies: List[Dict[str, str]] = []
        self.working_proxies: List[Dict[str, str]] = []
        self.failed_proxies: List[Dict[str, str]] = []
        
        # إحصائيات
        self.stats = {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "rotations": 0
        }
        
        # قفل للـ threading
        self._lock = threading.Lock()
        
        # تحميل البروكسيات من الملف
        self._load_proxies_from_file()
        
        logger.info(f"🚀 Proxy Manager initialized with {len(self.proxies)} proxies from file")
    
    def _load_proxies_from_file(self) -> None:
        """تحميل البروكسيات من الملف التقليدي"""
        try:
            path = Path(self.proxy_file)
            if not path.exists():
                logger.warning(f"⚠️ Proxy file not found: {self.proxy_file}")
                # إنشاء ملف فارغ كمثال
                with open(self.proxy_file, 'w') as f:
                    f.write("# Add your proxies here in format: ip:port:username:password\n")
                logger.info(f"📁 Created empty proxy file: {self.proxy_file}")
                return
            
            with open(path, 'r', encoding='utf-8') as f:
                lines = [line.strip() for line in f if line.strip() and not line.startswith('#')]
            
            for line in lines:
                proxy = self._parse_proxy_line(line)
                if proxy:
                    self.proxies.append(proxy)
            
            logger.success(f"📁 Loaded {len(self.proxies)} proxies from file")
            
        except Exception as e:
            logger.error(f"❌ Failed to load proxies from file: {e}")
    
    def _parse_proxy_line(self, line: str) -> Optional[Dict[str, str]]:
        """تحليل سطر بروكسي من الملف"""
        try:
            # تنسيق p.txt القديم: geo.g-w.info:10443:user:pass
            parts = line.split(":")
            
            if len(parts) == 4:
                host, port, username, password = parts
                proxy_url = f"http://{username}:{password}@{host}:{port}"
                https_url = f"https://{username}:{password}@{host}:{port}"
                
                return {
                    "http": proxy_url,
                    "https": https_url,
                    "host": host,
                    "port": port,
                    "username": username,
                    "password": password,
                    "source": "file"
                }
            elif len(parts) == 2:
                host, port = parts
                proxy_url = f"http://{host}:{port}"
                
                return {
                    "http": proxy_url,
                    "https": proxy_url.replace("http://", "https://"),
                    "host": host,
                    "port": port,
                    "username": None,
                    "password": None,
                    "source": "file"
                }
            else:
                logger.warning(f"⚠️ Invalid proxy format: {line}")
                return None
                
        except Exception as e:
            logger.debug(f"Failed to parse proxy line '{line}': {e}")
            return None
    
    def get_proxy(self, require_working: bool = True) -> Optional[Dict[str, str]]:
        """
        الحصول على بروكسي للاستخدام
        
        Args:
            require_working: يتطلب بروكسي عامل (سيتم اختباره)
        
        Returns:
            بروكسي مناسب
        """
        with self._lock:
            self.stats["total_requests"] += 1
            
            # محاولة استخدام بروكسي عامل من القائمة
            if require_working and self.working_proxies:
                proxy = random.choice(self.working_proxies)
                self.stats["successful_requests"] += 1
                return proxy
            
            # الرجوع إلى القائمة العادية
            if self.proxies:
                proxy = random.choice(self.proxies)
                self.stats["successful_requests"] += 1
                return proxy
            
            logger.warning("⚠️ No proxies available")
            self.stats["failed_requests"] += 1
            return None
    
    def test_proxy(self, proxy: Dict[str, str]) -> bool:
        """اختبار بروكسي"""
        try:
            test_url = settings.PROXY_TEST_URL
            response = requests.get(
                test_url,
                proxies={"http": proxy["http"], "https": proxy["https"]},
                timeout=settings.PROXY_TEST_TIMEOUT,
                headers={"user-agent": settings.USER_AGENT}
            )
            return response.status_code == 200
        except Exception as e:
            logger.debug(f"Proxy test failed: {e}")
            return False
    
    def get_working_proxy(self, max_attempts: int = 5) -> Optional[Dict[str, str]]:
        """
        الحصول على بروكسي يعمل مع اختباره
        
        Args:
            max_attempts: عدد المحاولات القصوى
        
        Returns:
            بروكسي يعمل
        """
        for attempt in range(max_attempts):
            proxy = self.get_proxy(require_working=False)
            
            if not proxy:
                continue
            
            if self.test_proxy(proxy):
                logger.info(f"✅ Found working proxy after {attempt + 1} attempts: {proxy['host']}")
                
                # إضافة إلى قائمة العاملين
                with self._lock:
                    if proxy not in self.working_proxies:
                        self.working_proxies.append(proxy)
                
                return proxy
            
            logger.debug(f"🔄 Proxy {proxy.get('host')} failed, trying another...")
        
        logger.warning("⚠️ No working proxy found after maximum attempts")
        return self.get_proxy(require_working=False)
    
    def mark_proxy_failed(self, proxy: Dict[str, str]) -> None:
        """
        تسجيل فشل بروكسي
        
        Args:
            proxy: البروكسي الفاشل
        """
        with self._lock:
            self.stats["failed_requests"] += 1
            
            # إزالة من قائمة العاملين إذا كان موجوداً
            if proxy in self.working_proxies:
                self.working_proxies.remove(proxy)
                if proxy not in self.failed_proxies:
                    self.failed_proxies.append(proxy)
            
            logger.debug(f"❌ Proxy marked as failed: {proxy.get('host')}")
    
    def mark_proxy_success(self, proxy: Dict[str, str]) -> None:
        """
        تسجيل نجاح بروكسي
        
        Args:
            proxy: البروكسي الناجح
        """
        with self._lock:
            self.stats["successful_requests"] += 1
            
            if proxy not in self.working_proxies:
                self.working_proxies.append(proxy)
            
            # إزالة من قائمة الفاشلين إذا كان موجوداً
            if proxy in self.failed_proxies:
                self.failed_proxies.remove(proxy)
    
    def rotate_proxy(self, current_proxy: Dict[str, str]) -> Optional[Dict[str, str]]:
        """
        تدوير البروكسي (استبدال البروكسي الحالي)
        
        Args:
            current_proxy: البروكسي الحالي
        
        Returns:
            بروكسي جديد
        """
        with self._lock:
            self.stats["rotations"] += 1
            
            # إزالة البروكسي الحالي من قائمة العاملين
            if current_proxy in self.working_proxies:
                self.working_proxies.remove(current_proxy)
                self.failed_proxies.append(current_proxy)
            
            # الحصول على بروكسي جديد
            new_proxy = self.get_proxy(require_working=True)
            
            if new_proxy:
                logger.info(f"🔄 Rotated proxy: {current_proxy.get('host')} -> {new_proxy.get('host')}")
            
            return new_proxy
    
    def get_stats(self) -> Dict[str, any]:
        """الحصول على إحصائيات الاستخدام"""
        stats = self.stats.copy()
        stats.update({
            "total_proxies": len(self.proxies),
            "working_proxies": len(self.working_proxies),
            "failed_proxies": len(self.failed_proxies),
            "success_rate": (self.stats["successful_requests"] / max(self.stats["total_requests"], 1)) * 100
        })
        return stats
    
    def test_all_proxies(self, max_workers: int = 5) -> None:
        """
        اختبار جميع البروكسيات
        
        Args:
            max_workers: عدد المحاولات المتزامنة
        """
        logger.info("🧪 Testing all proxies...")
        
        import concurrent.futures
        
        def test_proxy(proxy):
            try:
                if self.test_proxy(proxy):
                    return proxy, True
                return proxy, False
            except:
                return proxy, False
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            results = list(executor.map(test_proxy, self.proxies))
        
        self.working_proxies = []
        self.failed_proxies = []
        
        for proxy, success in results:
            if success:
                self.working_proxies.append(proxy)
            else:
                self.failed_proxies.append(proxy)
        
        logger.success(f"✅ Proxy test complete: {len(self.working_proxies)} working, {len(self.failed_proxies)} failed")