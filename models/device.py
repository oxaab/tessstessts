"""
نماذج الأجهزة - مع إضافة user_agent
"""

from pydantic import BaseModel
import random


class DeviceProfile(BaseModel):
    """نموذج بيانات الجهاز"""
    brand: str
    model: str
    os_version: str
    carrier_en: str
    governorate: str
    time_zone: str = "Africa/Cairo"

    class Config:
        from_attributes = True


class DeviceIDs(BaseModel):
    """هويات الجهاز - مع إضافة user_agent"""
    perseus_session_id: str
    perseus_client_id: str
    x_device_id: str
    braze_id: str
    push_token: str
    user_agent: str  # الحقل الجديد


class DeviceGenerator:
    """مولد الأجهزة العشوائية"""
    
    CARRIERS = ["Vodafone", "Orange", "Etisalat", "WE"]
    GOVERNORATES = ["Cairo", "Alexandria", "Giza", "Mansoura", "Tanta", "Asyut"]
    BRANDS = {

"samsung":[
"SM-S928B","SM-S926B","SM-S921B",
"SM-S918B","SM-S916B","SM-S911B",
"SM-S908B","SM-S906B","SM-S901B",
"SM-G998B","SM-G996B","SM-G991B",
"SM-A546E","SM-A536E","SM-A525F",
"SM-A325F","SM-A235F","SM-A135F",
"SM-M546B","SM-M336B","SM-M315F"
],

"xiaomi":[
"2311DRK48G","2211133G","2210132G",
"2201123G","2201122G","2112123AG",
"M2101K6G","M2012K11AG"
],

"redmi":[
"23021RAAEG","22120RN86G",
"22041219G","21091116UG",
"2201116SG"
],

"poco":[
"23013PC75G",
"22021211RG",
"21121210G",
"M2102J20SG"
],

"oppo":[
"CPH2525","CPH2467","CPH2387",
"CPH2365","CPH2235","CPH2207"
],

"vivo":[
"V2338","V2314","V2244",
"V2230","V2154","V2111"
],

"realme":[
"RMX3710","RMX3760",
"RMX3561","RMX3472",
"RMX3388","RMX3363"
],

"infinix":[
"X6833B","X6817","X6815",
"X690B","X693","X665"
],

"tecno":[
"CK8n","CK7n","KG5k",
"KG6","KG7n","CH6"
],

"itel":[
"A70","A60","A49",
"P40","P38"
],

"huawei":[
"NOH-NX9","ANA-NX9",
"ELS-NX9","SEA-LX9",
"JNY-LX1"
],

"honor":[
"CRT-NX1","NTH-NX9",
"TFY-LX1","BVL-N49"
],

"apple":[
"iPhone12","iPhone13","iPhone14",
"iPhone14Pro","iPhone15","iPhone15Pro"
],

"nokia":[
"TA-1398","TA-1418",
"TA-1370","TA-1352"
],

"google":[
"Pixel5","Pixel6",
"Pixel7","Pixel8"
],

"motorola":[
"XT2143-1","XT2173-3",
"XT2201-1"
],

"nothing":[
"A063","A065"
],

"sico":[
"NileX","Topaz","Diamond"
]

}
    
    @classmethod
    def generate(cls) -> DeviceProfile:
        """توليد جهاز عشوائي"""
        brand = random.choice(list(cls.BRANDS.keys()))
        return DeviceProfile(
            brand=brand,
            model=random.choice(cls.BRANDS[brand]),
            os_version=str(random.randint(29, 33)),
            carrier_en=random.choice(cls.CARRIERS),
            governorate=random.choice(cls.GOVERNORATES)
        )