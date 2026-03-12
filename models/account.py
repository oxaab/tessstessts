"""
نموذج الحساب - مع جميع الحقول المطلوبة للمراحل الـ 6
"""

from pydantic import BaseModel, EmailStr, Field
from typing import Optional, Dict, Any, List
from datetime import datetime
import json
import time


class Account(BaseModel):
    """نموذج الحساب مع جميع الحقول للمراحل الـ 6"""
    
    # ========== المعلومات الأساسية ==========
    id: Optional[int] = None
    email: EmailStr
    password: str
    
    # ========== المرحلة 2: رقم الهاتف ==========
    phone_number: Optional[str] = Field(None, description="رقم الهاتف المفعل")
    
    # ========== المرحلة 3: العنوان ==========
    address_id: Optional[str] = Field(None, description="معرف العنوان من API")
    area_id: Optional[int] = Field(None, description="معرف المنطقة")
    area_name: Optional[str] = Field(None, description="اسم المنطقة")
    street: Optional[str] = Field(None, description="الشارع")
    building_no: Optional[str] = Field(None, description="رقم المبنى")
    floor: Optional[str] = Field(None, description="الطابق")
    suite: Optional[str] = Field(None, description="الشقة")
    address_created_at: Optional[int] = Field(None, description="وقت إنشاء العنوان")
    
    # ========== المرحلة 4: السلة ==========
    cart_id: Optional[str] = Field(None, description="معرف السلة")
    
    # ========== معلومات الجهاز والتسجيل ==========
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    brand: Optional[str] = None
    model: Optional[str] = None
    os_version: Optional[str] = None
    x_device_id: Optional[str] = Field(None, description="Device ID generated before registration")
    x_device_token: Optional[str] = Field(None, description="Device token received from server")
    perseus_session_id: Optional[str] = None
    perseus_client_id: Optional[str] = None
    braze_id: Optional[str] = None
    
    # ========== التوكنات ==========
    access_token: Optional[str] = None
    refresh_token: Optional[str] = Field(None, description="Token to refresh access_token")
    expires_in: Optional[int] = Field(None, description="Token expiration time in seconds")
    token_timestamp: Optional[int] = Field(None, description="Unix timestamp when token was obtained")
    
    # ========== البيانات الإضافية ==========
    headers: Optional[Dict[str, Any]] = None
    user_agent: Optional[str] = Field(None, description="User-Agent string used for requests")
    
    # ========== المرحلة 5: القسيمة ==========
    voucher_response: str = "لم يتم التجربة بعد"
    voucher_id: Optional[str] = Field(None, description="معرف القسيمة بعد التفعيل")
    
    # ========== بيانات العميل ==========
    customer_id: Optional[str] = None
    cookies: Optional[str] = None
    
    # ========== توقيتات ==========
    created_at: Optional[datetime] = None
    last_activity: Optional[int] = Field(None, description="آخر نشاط على الحساب")
    perseus_updated_at: Optional[int] = Field(None, description="آخر تحديث لـ Perseus IDs")

    class Config:
        from_attributes = True

    def is_token_expired(self) -> bool:
        """التحقق مما إذا كان التوكن منتهي الصلاحية"""
        if not self.token_timestamp or not self.expires_in:
            return True
        current_time = int(time.time())
        return (current_time - self.token_timestamp) >= self.expires_in
    
    def should_update_perseus(self) -> bool:
        """التحقق مما إذا كان يجب تحديث Perseus IDs (كل 30 دقيقة)"""
        if not self.perseus_updated_at:
            return True
        current_time = int(time.time())
        return (current_time - self.perseus_updated_at) >= 1800  # 30 دقيقة = 1800 ثانية

    def has_phone(self) -> bool:
        """التحقق من وجود رقم هاتف"""
        return bool(self.phone_number)

    def has_address(self) -> bool:
        """التحقق من وجود عنوان"""
        return bool(self.address_id)

    def has_cart(self) -> bool:
        """التحقق من وجود سلة"""
        return bool(self.cart_id)

    def has_voucher(self) -> bool:
        """التحقق من وجود قسيمة صالحة"""
        return bool(self.voucher_id) or (self.voucher_response and "isSuccess\":true" in self.voucher_response)

    def is_ready_for_order(self) -> bool:
        """التحقق من أن الحساب جاهز للطلب النهائي"""
        return (self.has_phone() and 
                self.has_address() and 
                self.has_cart() and 
                self.has_voucher() and 
                not self.is_token_expired())

    @classmethod
    def from_db_row(cls, row: Dict[str, Any]) -> 'Account':
        """إنشاء كائن Account من صف قاعدة البيانات"""
        if row.get('headers') and isinstance(row['headers'], str):
            try:
                row['headers'] = json.loads(row['headers'])
            except:
                row['headers'] = {}
        
        # استخراج voucher_id من voucher_response إذا وجد
        if row.get('voucher_response') and isinstance(row['voucher_response'], str):
            try:
                v_data = json.loads(row['voucher_response'])
                if v_data.get('result', {}).get('customerVoucherId'):
                    row['voucher_id'] = v_data['result']['customerVoucherId']
            except:
                pass
        
        return cls(**row)

    def to_dict(self) -> Dict[str, Any]:
        """تحويل الكائن إلى قاموس للتخزين في قاعدة البيانات"""
        data = self.dict(exclude_none=True)
        if 'headers' in data and isinstance(data['headers'], dict):
            data['headers'] = json.dumps(data['headers'], ensure_ascii=False)
        return data


class AccountCreate(BaseModel):
    """نموذج إنشاء حساب جديد"""
    email: EmailStr
    password: str
    phone_number: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    brand: str
    model: str
    os_version: str
    x_device_id: str
    x_device_token: Optional[str] = None
    perseus_session_id: str
    perseus_client_id: str
    braze_id: str
    access_token: str
    refresh_token: Optional[str] = None
    expires_in: Optional[int] = None
    token_timestamp: Optional[int] = None
    headers: Dict[str, Any]
    customer_id: Optional[str] = None
    cookies: Optional[str] = None
    user_agent: Optional[str] = None


class AccountUpdate(BaseModel):
    """نموذج تحديث بيانات الحساب"""
    phone_number: Optional[str] = None
    address_id: Optional[str] = None
    area_id: Optional[int] = None
    area_name: Optional[str] = None
    street: Optional[str] = None
    building_no: Optional[str] = None
    floor: Optional[str] = None
    suite: Optional[str] = None
    address_created_at: Optional[int] = None
    cart_id: Optional[str] = None
    voucher_response: Optional[str] = None
    voucher_id: Optional[str] = None
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None
    expires_in: Optional[int] = None
    token_timestamp: Optional[int] = None
    last_activity: Optional[int] = None
    perseus_updated_at: Optional[int] = None


class AccountFilters(BaseModel):
    """نموذج فلترة الحسابات"""
    has_phone: Optional[bool] = None
    has_address: Optional[bool] = None
    has_cart: Optional[bool] = None
    has_voucher: Optional[bool] = None
    is_ready_for_order: Optional[bool] = None
    email_contains: Optional[str] = None
    created_after: Optional[datetime] = None
    created_before: Optional[datetime] = None
    limit: int = 10
    offset: int = 0