import sys
from pathlib import Path
from loguru import logger
from config.settings import settings

def setup_logger():
    """إعداد نظام التسجيل"""
    
    # إزالة المعالج الافتراضي
    logger.remove()
    
    # تنسيق الرسائل
    log_format = (
        "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
        "<level>{message}</level>"
    )
    
    # إضافة معالج للمخرجات (ملون)
    logger.add(
        sys.stdout,
        format=log_format,
        level=settings.LOG_LEVEL,
        colorize=True
    )
    
    # إضافة معالج للملف
    log_path = Path(settings.LOG_FILE)
    logger.add(
        log_path,
        format=log_format,
        level=settings.LOG_LEVEL,
        rotation="10 MB",
        retention="30 days",
        compression="zip",
        colorize=False
    )
    
    logger.info(f"🚀 Logger initialized - Level: {settings.LOG_LEVEL}")