#!/usr/bin/env python3
"""
سكريبت إضافة عنوان للحسابات المفعلة في successful_accounts_turbo
مع حفظ address_id في قاعدة البيانات
"""

import sys
import time
import json
from typing import Optional, Dict, Any
from loguru import logger

from config.settings import settings
from utils.logger import setup_logger
from database.migrations import create_tables
from database.repositories.account_repository import AccountRepository
from services.order_placer import OrderPlacerService
from services.token_refresh_service import TokenRefreshService


def print_banner():
    """طباعة شعار البرنامج"""
    banner = """
    ╔══════════════════════════════════════════════════════════╗
    ║     📍 Talabat Address Adder - Database Version         ║
    ║        Save address_id to successful_accounts_turbo     ║
    ╚══════════════════════════════════════════════════════════╝
    """
    print(banner)
    print(f"⚙️  Environment: {settings.LOG_LEVEL}")
    print("=" * 60)


def get_accounts_with_phones(account_repo, limit: int = 10) -> list:
    """
    جلب الحسابات التي لها رقم هاتف من successful_accounts_turbo
    """
    from models.account import Account
    
    query = """
        SELECT * FROM successful_accounts_turbo 
        WHERE phone_number IS NOT NULL AND phone_number != ''
        LIMIT %s
    """
    rows = account_repo.execute_query(query, (limit,))
    
    accounts = []
    if rows:
        for row in rows:
            try:
                accounts.append(Account.from_db_row(row))
            except Exception as e:
                logger.error(f"Error parsing account: {e}")
    
    return accounts


def save_address_id_to_database(account_repo, account_id: int, address_id: str) -> bool:
    """
    حفظ address_id في جدول successful_accounts_turbo
    """
    try:
        import time
        update_data = {
            "address_id": address_id,
            "last_activity": int(time.time())
        }
        
        # تحديث في successful_accounts_turbo
        result = account_repo.update_account(account_id, update_data, table="successful_accounts_turbo")
        
        if result:
            logger.success(f"💾 Address ID {address_id} saved to database for account {account_id}")
            return True
        else:
            logger.error(f"❌ Failed to save address ID to database")
            return False
            
    except Exception as e:
        logger.error(f"❌ Error saving address ID: {e}")
        return False


def add_address_flow():
    """تدفق إضافة عنوان للحسابات المفعلة مع حفظ address_id"""
    
    logger.info("📍 Starting Address Addition Flow")
    
    account_repo = AccountRepository()
    order_placer = OrderPlacerService(account_repo=account_repo)
    token_service = TokenRefreshService(account_repo=account_repo)
    
    while True:
        try:
            print("\n" + "=" * 60)
            print("📋 ADDRESS ADDITION MENU")
            print("=" * 60)
            print("1. 📍 Add address to one account")
            print("2. 📍📍 Add addresses to multiple accounts")
            print("3. 📊 Show accounts with phone numbers")
            print("4. ❌ Exit")
            print("=" * 60)
            
            choice = input("\n[?] Choose an option (1-4): ").strip()
            
            if choice == '1':
                # إضافة عنوان لحساب واحد
                add_single_address(account_repo, order_placer, token_service)
                
            elif choice == '2':
                # إضافة عنوان لعدة حسابات
                count = input("[?] How many accounts to add addresses to? ").strip()
                if count.isdigit():
                    add_multiple_addresses(int(count), account_repo, order_placer, token_service)
                else:
                    logger.warning("⚠️ Please enter a valid number")
                    
            elif choice == '3':
                # عرض الحسابات التي لها رقم هاتف
                show_accounts_with_phones(account_repo)
                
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


def show_accounts_with_phones(account_repo):
    """عرض الحسابات التي لها رقم هاتف مع address_id"""
    
    logger.info("📊 Fetching accounts with phone numbers...")
    
    query = """
        SELECT id, email, brand, model, customer_id, phone_number, address_id 
        FROM successful_accounts_turbo 
        WHERE phone_number IS NOT NULL AND phone_number != ''
        LIMIT 20
    """
    
    rows = account_repo.execute_query(query, ())
    
    if not rows:
        logger.info("⚠️ No accounts with phone numbers found")
        return
    
    print(f"\n📋 Accounts with phone numbers ({len(rows)}):")
    print("-" * 120)
    print(f"{'ID':<5} {'Email':<30} {'Device':<20} {'Phone':<15} {'Address ID':<36}")
    print("-" * 120)
    
    for row in rows:
        device = f"{row.get('brand', '')} {row.get('model', '')}"[:20]
        phone = row.get('phone_number', '') or 'N/A'
        address = row.get('address_id', '') or 'Not set'
        address_short = address[:20] + '...' if len(address) > 20 else address
        print(f"{row.get('id', ''):<5} {row.get('email', ''):<30} {device:<20} {phone:<15} {address_short:<36}")
    
    print("-" * 120)


def add_single_address(account_repo, order_placer, token_service):
    """إضافة عنوان لحساب واحد وحفظه في قاعدة البيانات"""
    
    # جلب حساب مفعل له رقم هاتف
    accounts = get_accounts_with_phones(account_repo, limit=1)
    
    if not accounts:
        logger.warning("⚠️ No accounts with phone numbers found")
        logger.info("💡 Tip: First add phone numbers using Stage 2")
        return
    
    account = accounts[0]
    process_account_address(account, account_repo, order_placer, token_service)


def add_multiple_addresses(count, account_repo, order_placer, token_service):
    """إضافة عنوان لعدة حسابات وحفظها في قاعدة البيانات"""
    
    # جلب حسابات مفعلة لها أرقام هواتف
    accounts = get_accounts_with_phones(account_repo, limit=count)
    
    if not accounts:
        logger.warning("⚠️ No accounts with phone numbers found")
        return
    
    logger.info(f"📊 Found {len(accounts)} accounts to add addresses")
    
    success_count = 0
    for i, account in enumerate(accounts, 1):
        print(f"\n{'='*60}")
        logger.info(f"Processing account {i}/{len(accounts)}: {account.email}")
        
        if process_account_address(account, account_repo, order_placer, token_service):
            success_count += 1
        
        if i < len(accounts):
            time.sleep(2)
    
    logger.success(f"✅ Added addresses to {success_count}/{len(accounts)} accounts")


def process_account_address(account, account_repo, order_placer, token_service):
    """معالجة حساب واحد لإضافة العنوان وحفظه في قاعدة البيانات"""
    
    # التأكد من صحة التوكن
    logger.info("🔄 Checking token validity...")
    account = token_service.ensure_valid_token(account)
    if not account:
        logger.error(f"❌ Failed to validate token for {account.email}")
        return False
    
    # عرض معلومات الحساب
    print(f"\n📋 Account Details:")
    print(f"  📧 Email: {account.email}")
    print(f"  📱 Device: {account.brand} {account.model}")
    print(f"  🆔 Customer ID: {account.customer_id}")
    print(f"  📞 Phone: {account.phone_number}")
    
    # التأكد من وجود رقم هاتف
    if not account.phone_number:
        logger.error("❌ Account has no phone number")
        return False
    
    phone = account.phone_number
    
    # إضافة العنوان
    try:
        # استخراج توكن سجما للمسار home
        logger.info("🔄 Getting segment token...")
        segment_token = order_placer._get_segment_token(account, "home")
        if not segment_token:
            logger.error("❌ Failed to get segment token")
            return False
        
        # إضافة العنوان
        logger.info(f"📍 Adding address for {account.email} with phone {phone}...")
        address_id, address_v2 = order_placer._add_address(account, segment_token, phone)
        
        if address_id:
            logger.success(f"✅ Address added successfully: {address_id}")
            
            # ✅ حفظ address_id في قاعدة البيانات
            save_success = save_address_id_to_database(account_repo, account.id, address_id)
            
            if save_success:
                logger.success(f"✅ Address ID saved to database for {account.email}")
            else:
                logger.warning(f"⚠️ Address added but failed to save to database for {account.email}")
            
            return True
        else:
            logger.error(f"❌ Failed to add address for {account.email}")
            return False
            
    except Exception as e:
        logger.error(f"❌ Error adding address for {account.email}: {e}")
        return False


def main():
    """الدالة الرئيسية"""
    
    setup_logger()
    print_banner()
    
    try:
        create_tables()
        add_address_flow()
        
    except KeyboardInterrupt:
        logger.info("\n👋 Program terminated by user")
    except Exception as e:
        logger.error(f"💥 Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()