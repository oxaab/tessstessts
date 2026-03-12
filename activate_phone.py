#!/usr/bin/env python3
"""
سكريبت إضافة أرقام هواتف للحسابات المفعلة في successful_accounts_turbo
"""

import sys
import time
from loguru import logger

from config.settings import settings
from utils.logger import setup_logger
from database.migrations import create_tables
from database.repositories.account_repository import AccountRepository
from services.phone_activation_service import PhoneActivationService
from services.token_refresh_service import TokenRefreshService


def print_banner():
    """طباعة شعار البرنامج"""
    banner = """
    ╔══════════════════════════════════════════════════════════╗
    ║     📱 Talabat Phone Number Adder - Professional Edition  ║
    ║        Add phone numbers to activated accounts          ║
    ╚══════════════════════════════════════════════════════════╝
    """
    print(banner)
    print(f"⚙️  Environment: {settings.LOG_LEVEL}")
    print("=" * 60)


def add_phone_flow():
    """تدفق إضافة أرقام الهواتف للحسابات المفعلة"""
    
    logger.info("📱 Starting Phone Number Addition Flow")
    
    account_repo = AccountRepository()
    activation_service = PhoneActivationService(account_repo=account_repo)
    token_service = TokenRefreshService(account_repo=account_repo)
    
    while True:
        try:
            print("\n" + "=" * 60)
            print("📋 PHONE ADDITION MENU")
            print("=" * 60)
            print("1. 📱 Add phone to one activated account")
            print("2. 📱📱 Add phones to multiple accounts")
            print("3. 📊 Show accounts without phones")
            print("4. ❌ Exit")
            print("=" * 60)
            
            choice = input("\n[?] Choose an option (1-4): ").strip()
            
            if choice == '1':
                # إضافة رقم لهاتف واحد
                add_single_phone(account_repo, activation_service, token_service)
                
            elif choice == '2':
                # إضافة أرقام لعدة حسابات
                count = input("[?] How many accounts to add phones to? ").strip()
                if count.isdigit():
                    add_multiple_phones(int(count), account_repo, activation_service, token_service)
                else:
                    logger.warning("⚠️ Please enter a valid number")
                    
            elif choice == '3':
                # عرض الحسابات بدون أرقام
                show_accounts_without_phones(account_repo)
                
            elif choice == '4':
                logger.info("👋 Goodbye!")
                break
                
            else:
                logger.warning("⚠️ Invalid option, please try again")
                
        except KeyboardInterrupt:
            logger.info("🛑 Process interrupted by user")
            break
        except Exception as e:
            logger.error(f"❌ Error: {e}")
            time.sleep(2)


def show_accounts_without_phones(account_repo):
    """عرض الحسابات المفعلة التي ليس لديها أرقام هواتف"""
    
    logger.info("📊 Fetching activated accounts without phone numbers...")
    
    # استعلام مباشر
    query = """
        SELECT id, email, brand, model, customer_id 
        FROM successful_accounts_turbo 
        WHERE (phone_number IS NULL OR phone_number = '')
        LIMIT 20
    """
    
    rows = account_repo.execute_query(query, ())
    
    if not rows:
        logger.info("✅ All activated accounts have phone numbers!")
        return
    
    print(f"\n📋 Accounts without phone numbers ({len(rows)}):")
    print("-" * 80)
    print(f"{'ID':<5} {'Email':<30} {'Device':<20} {'Customer ID':<15}")
    print("-" * 80)
    
    for row in rows:
        device = f"{row.get('brand', '')} {row.get('model', '')}"[:20]
        print(f"{row.get('id', ''):<5} {row.get('email', ''):<30} {device:<20} {row.get('customer_id', ''):<15}")
    
    print("-" * 80)


def add_single_phone(account_repo, activation_service, token_service):
    """إضافة رقم هاتف لحساب واحد"""
    
    # جلب حساب مفعل بدون رقم هاتف
    accounts = activation_service.get_activated_accounts(limit=1)
    
    if not accounts:
        logger.warning("⚠️ No activated accounts without phone numbers found")
        logger.info("💡 Tip: First create and activate accounts using Stage 1")
        return
    
    account = accounts[0]
    process_account_phone(account, account_repo, activation_service, token_service)


def add_multiple_phones(count, account_repo, activation_service, token_service):
    """إضافة أرقام هواتف لعدة حسابات"""
    
    # جلب حسابات مفعلة بدون أرقام هواتف
    accounts = activation_service.get_activated_accounts(limit=count)
    
    if not accounts:
        logger.warning("⚠️ No activated accounts without phone numbers found")
        return
    
    logger.info(f"📊 Found {len(accounts)} accounts to add phone numbers")
    
    success_count = 0
    for i, account in enumerate(accounts, 1):
        print(f"\n{'='*60}")
        logger.info(f"Processing account {i}/{len(accounts)}: {account.email}")
        
        if process_account_phone(account, account_repo, activation_service, token_service):
            success_count += 1
        
        if i < len(accounts):
            time.sleep(2)
    
    logger.success(f"✅ Added phones to {success_count}/{len(accounts)} accounts")


def process_account_phone(account, account_repo, activation_service, token_service):
    """معالجة حساب واحد لإضافة رقم الهاتف"""
    
    # عرض معلومات الحساب
    print(f"\n📋 Account Details:")
    print(f"  📧 Email: {account.email}")
    print(f"  📱 Device: {account.brand} {account.model}")
    print(f"  🆔 Customer ID: {account.customer_id}")
    print(f"  🌐 User-Agent: {account.user_agent[:50] if account.user_agent else 'Not set'}...")
    
    # Force refresh التوكن قبل البدء
    logger.info("🔄 Force refreshing token before adding phone...")
    account = token_service.force_refresh_token(account)
    if not account:
        logger.error(f"❌ Failed to refresh token for {account.email}")
        return False
    
    # إدخال رقم الهاتف
    phone = input("\n📞 Enter Egyptian phone number (e.g., 01001234567): ").strip()
    
    if not phone:
        logger.warning("⚠️ No phone number entered, skipping")
        return False
    
    # إضافة رقم الهاتف
    success = activation_service.activate_phone(account, phone)
    
    if success:
        logger.success(f"✅ Phone number added for {account.email}")
        return True
    else:
        logger.error(f"❌ Failed to add phone for {account.email}")
        return False


def main():
    """الدالة الرئيسية"""
    
    setup_logger()
    print_banner()
    
    try:
        create_tables()
        add_phone_flow()
        
    except KeyboardInterrupt:
        logger.info("\n👋 Program terminated by user")
    except Exception as e:
        logger.error(f"💥 Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()