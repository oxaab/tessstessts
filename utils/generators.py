"""
المولدات المساعدة - نسخة محدثة مع User-Agent الصحيح
"""

import secrets
import string
import time
import hashlib
import uuid
import random
from typing import Dict, Tuple
from models.device import DeviceProfile, DeviceIDs


class UserAgentGenerator:
    """توليد User-Agent صحيح بناءً على بيانات الجهاز"""
    
    @staticmethod
    def generate(device: DeviceProfile) -> str:
        """
        توليد User-Agent بتنسيق Dalvik الصحيح
        
        مثال: 
        "Dalvik/2.1.0 (Linux; U; Android 13; SM-G998B Build/TP1A.220624.014)"
        """
        android_versions = {
            "29": "10",  # Android 10
            "30": "11",  # Android 11
            "31": "12",  # Android 12
            "32": "12",  # Android 12L
            "33": "13",  # Android 13
        }
        
        android_version = android_versions.get(device.os_version, "13")
        
        # Build ID عشوائي
        build_ids = [
            "TP1A.220624.014",
            "SKQ1.211230.001",
            "SP1A.210812.016",
            "RQ3A.211001.001",
            "RP1A.201105.002"
        ]
        
        build_id = random.choice(build_ids)
        
        user_agent = f"Dalvik/2.1.0 (Linux; U; Android {android_version}; {device.model} Build/{build_id})"
        
        return user_agent


class PerseusGenerator:
    """توليد Perseus Client و Session IDs بالطريقة الجديدة"""
    
    @staticmethod
    def generate_random_number() -> int:
        """رقم عشوائي 18 digit مثل التطبيق"""
        return secrets.randbelow(9 * 10**17) + 10**17
    
    @staticmethod
    def generate_alpha_numeric(length: int = 10) -> str:
        """توليد نص عشوائي من حروف وأرقام"""
        chars = string.ascii_letters + string.digits
        return ''.join(secrets.choice(chars) for _ in range(length))
    
    @staticmethod
    def generate_perseus_id() -> str:
        """توليد Perseus ID كامل بالتنسيق الصحيح"""
        timestamp_ms = int(time.time() * 1000)
        random_number = PerseusGenerator.generate_random_number()
        suffix = PerseusGenerator.generate_alpha_numeric(10)
        return f"{timestamp_ms}.{random_number}.{suffix}"
    
    @staticmethod
    def generate_perseus_headers() -> Dict[str, str]:
        """توليد Perseus Client و Session IDs"""
        client_id = PerseusGenerator.generate_perseus_id()
        
        # session id غالبًا بيتولد بعده مباشرة
        time.sleep(0.001)
        
        session_id = PerseusGenerator.generate_perseus_id()
        
        return {
            "perseus-client-id": client_id,
            "perseus-session-id": session_id
        }


class IDGenerator:
    """توليد الهويات المختلفة"""
    
    @staticmethod
    def generate_device_ids(device: DeviceProfile) -> DeviceIDs:
        """توليد جميع هويات الجهاز"""
        # استخدام الطريقة الجديدة لتوليد Perseus IDs
        perseus = PerseusGenerator.generate_perseus_headers()
        
        # استخراج الـ IDs من النتائج
        perseus_client_id = perseus["perseus-client-id"]
        perseus_session_id = perseus["perseus-session-id"]
        
        # توليد x_device_id
        dev_str = f"{device.brand}_{device.model}_{device.os_version}_{random.random()}"
        x_device_id = hashlib.sha1(dev_str.encode()).hexdigest()[:16].lower()
        
        # توليد push_token
        chars = string.ascii_letters + string.digits + "_-"
        push_token = f"{''.join(secrets.choice(chars) for _ in range(32))}:{''.join(secrets.choice(chars) for _ in range(100))}"
        
        # توليد User-Agent الصحيح
        user_agent = UserAgentGenerator.generate(device)
        
        return DeviceIDs(
            perseus_session_id=perseus_session_id,
            perseus_client_id=perseus_client_id,
            x_device_id=x_device_id,
            braze_id=str(uuid.uuid4()),
            push_token=push_token,
            user_agent=user_agent  # إضافة user-agent إلى النموذج
        )


class PasswordGenerator:
    """توليد كلمات مرور قوية"""
    
    @staticmethod
    def generate(length: int = 12) -> str:
        """توليد كلمة مرور عشوائية"""
        uppercase = secrets.choice(string.ascii_uppercase)
        lowercase = secrets.choice(string.ascii_lowercase)
        digit = secrets.choice(string.digits)
        special = secrets.choice("!@#$%")
        
        remaining = "".join(secrets.choice(string.ascii_letters + string.digits) 
                           for _ in range(length - 4))
        
        password_list = list(uppercase + lowercase + digit + special + remaining)
        random.shuffle(password_list)
        
        return "".join(password_list)


class EmailGenerator:
    """توليد عناوين بريد إلكتروني"""
    
    DOMAINS = ["gmail.com"]
    
    @classmethod
    def generate(cls, name: str = None) -> str:
        """توليد بريد إلكتروني عشوائي"""
        from faker import Faker
        fake = Faker()
        
        if not name:
            name = fake.first_name().lower()
        
        number = random.randint(1000, 9999)
        domain = random.choice(cls.DOMAINS)
        
        return f"{name}{number}@{domain}"