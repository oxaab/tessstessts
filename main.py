#!/usr/bin/env python3
"""
الملف الرئيسي - نظام أتمتة Talabat المتكامل
المراحل: إنشاء حساب ➜ تفعيل الهاتف ➜ فحص القسيمة ➜ إضافة عنوان ➜ إضافة منتجات ➜ تطبيق قسيمة على السلة ➜ تنفيذ طلب
"""

import sys
import time
import argparse
from typing import Optional, Dict, Any, List
from loguru import logger

from config.settings import settings
from services.order_placer import OrderPlacerService
from utils.logger import setup_logger
from database.migrations import create_tables
from database.repositories.account_repository import AccountRepository
from services.account_creator import AccountCreatorService
from services.voucher_checker import VoucherCheckerService
from services.phone_activation_service import PhoneActivationService
from services.token_refresh_service import TokenRefreshService
from services.apply_voucher_to_cart import ApplyVoucherService

# الخدمات الجديدة المتخصصة
from services.address_service import AddressService
from services.cart_service import CartService
from services.order_service import OrderService

from exceptions.custom_exceptions import AccountCreationError


def print_banner():
    """طباعة شعار البرنامج"""
    banner = """
    ╔═══════════════════════════════════════════════════════════════════════╗
    ║     🚀 Talabat Automation System - Complete Edition (7 in 1)          ║
    ║     📱 Account Creator | Phone | Voucher Check | Address | Cart       ║
    ║     🎫 Apply Voucher | Place Order                                    ║
    ╚═══════════════════════════════════════════════════════════════════════╝
    """
    print(banner)
    print(f"⚙️  Environment: {settings.LOG_LEVEL}")
    print("=" * 70)


# ============================================================================
# المرحلة 1: إنشاء الحسابات
# ============================================================================
def create_accounts_flow(batch_size: int = None):
    """
    المرحلة 1: إنشاء حسابات جديدة
    """
    logger.info("🚀 [Stage 1] Starting Account Creation Flow")
    
    account_repo = AccountRepository()
    creator = AccountCreatorService(account_repo=account_repo)
    
    # تحديد عدد الحسابات
    if batch_size is None:
        while True:
            try:
                count = input("\n[?] Number of accounts to create (0 to exit): ").strip()
                if not count.isdigit():
                    logger.warning("⚠️ Please enter a valid number")
                    continue
                batch_size = int(count)
                if batch_size == 0:
                    return
                break
            except KeyboardInterrupt:
                logger.info("🛑 Process interrupted by user")
                return
    
    logger.info(f"📊 Creating {batch_size} accounts...")
    
    success_count = 0
    failed_count = 0
    start_time = time.time()
    last_success_time = start_time
    
    for i in range(1, batch_size + 1):
        current_time = time.time()
        
        # التحقق من التجميد
        if current_time - last_success_time > 30:
            logger.warning("⚠️ No success for 30 seconds. Rotating proxy pool...")
            if hasattr(creator, 'proxy_manager') and creator.proxy_manager:
                creator.proxy_manager.working_proxies = []
                creator.proxy_manager.failed_proxies = []
            last_success_time = current_time
        
        logger.info(f"Creating account {i}/{batch_size}")
        
        try:
            result = creator.create_account()
            if result:
                success_count += 1
                last_success_time = time.time()
                logger.success(f"✅ Account {success_count} created: {result.get('email')}")
            else:
                failed_count += 1
        except Exception as e:
            logger.error(f"❌ Critical error: {e}")
            failed_count += 1
        
        # عرض التقدم
        if i % 5 == 0 or i == batch_size:
            elapsed = time.time() - start_time
            logger.info(f"📊 Progress: {i}/{batch_size} | ✅ Success: {success_count} | ❌ Failed: {failed_count}")
        
        time.sleep(0.5)
    
    elapsed = time.time() - start_time
    logger.success(f"✅ [Stage 1 Complete] {success_count} accounts created in {elapsed:.0f}s")
    return success_count, failed_count


# ============================================================================
# المرحلة 2: تفعيل رقم الهاتف (للحسابات المفعلة في successful_accounts_turbo)
# ============================================================================
def add_phone_to_activated_accounts_flow(batch_size: int = 1):
    """
    المرحلة 2: إضافة رقم هاتف للحسابات المفعلة في successful_accounts_turbo
    """
    logger.info("📱 [Stage 2] Adding Phone Numbers to Activated Accounts")
    
    account_repo = AccountRepository()
    activation_service = PhoneActivationService(account_repo=account_repo)
    token_service = TokenRefreshService(account_repo=account_repo)
    
    # جلب الحسابات المفعلة التي ليس لديها رقم هاتف
    accounts = activation_service.get_activated_accounts(limit=batch_size)
    
    if not accounts:
        logger.warning("⚠️ No activated accounts without phone numbers found")
        logger.info("💡 Tip: First create and activate accounts using Stage 1")
        return
    
    logger.info(f"📊 Found {len(accounts)} activated accounts to add phone numbers")
    
    success_count = 0
    for i, account in enumerate(accounts, 1):
        print(f"\n{'='*60}")
        logger.info(f"Processing account {i}/{len(accounts)}: {account.email}")
        
        # Force refresh التوكن قبل البدء
        logger.info("🔄 Force refreshing token before adding phone...")
        account = token_service.force_refresh_token(account)
        if not account:
            logger.error(f"❌ Failed to refresh token for {account.email}")
            continue
        
        # عرض معلومات الحساب
        print(f"\n📋 Account Details:")
        print(f"  📧 Email: {account.email}")
        print(f"  📱 Device: {account.brand} {account.model}")
        print(f"  🆔 Customer ID: {account.customer_id}")
        print(f"  🌐 User-Agent: {account.user_agent[:50] if account.user_agent else 'Not set'}...")
        print(f"  🔑 Token expires: {account.expires_in} seconds")
        
        # إدخال رقم الهاتف
        phone = input("\n📞 Enter phone number (e.g., 01001234567): ").strip()
        
        if not phone:
            logger.warning("⚠️ No phone number entered, skipping")
            continue
        
        # إضافة رقم الهاتف
        if activation_service.activate_phone(account, phone):
            success_count += 1
            logger.success(f"✅ Phone number added for account {i}")
        else:
            logger.error(f"❌ Failed to add phone for account {i}")
        
        if i < len(accounts):
            time.sleep(2)
    
    logger.success(f"✅ [Stage 2 Complete] Added phones to {success_count}/{len(accounts)} accounts")
    return success_count


# ============================================================================
# المرحلة 3: فحص القسيمة (Voucher Check)
# ============================================================================
def check_voucher_flow(batch_size: int = 1, promo_code: str = "NEW100"):
    """
    المرحلة 3: فحص القسيمة على الحسابات من accounts_turbo
    - الناجح يذهب إلى successful_accounts_turbo
    - الفاشل يذهب إلى failed_accounts_turbo
    """
    logger.info("🎫 [Stage 3] Starting Voucher Check Flow")
    
    account_repo = AccountRepository()
    voucher_checker = VoucherCheckerService(account_repo=account_repo)
    token_service = TokenRefreshService(account_repo=account_repo)
    
    # جلب حسابات غير مختبرة من accounts_turbo
    accounts = voucher_checker.get_untested_accounts(limit=batch_size)
    
    if not accounts:
        logger.warning("⚠️ No untested accounts found in accounts_turbo")
        logger.info("💡 Tip: First create accounts using Stage 1")
        return
    
    logger.info(f"📊 Found {len(accounts)} accounts to test voucher")
    
    success_count = 0
    failed_count = 0
    
    for i, account in enumerate(accounts, 1):
        print(f"\n{'='*60}")
        logger.info(f"Testing account {i}/{len(accounts)}: {account.email}")
        
        # عرض معلومات الحساب
        print(f"\n📋 Account Details:")
        print(f"  📧 Email: {account.email}")
        print(f"  📱 Device: {account.brand} {account.model}")
        print(f"  🆔 Customer ID: {account.customer_id}")
        print(f"  🔑 Token expires: {account.expires_in} seconds")
        
        # تطبيق القسيمة
        try:
            is_valid = voucher_checker.check_voucher(account, promo_code)
            
            if is_valid:
                success_count += 1
                logger.success(f"✅ Account {i} - Voucher VALID -> Moved to successful_accounts_turbo")
            else:
                failed_count += 1
                logger.warning(f"⚠️ Account {i} - Voucher INVALID -> Moved to failed_accounts_turbo")
                
        except Exception as e:
            failed_count += 1
            logger.error(f"❌ Error testing account {i}: {e}")
            # نقل للفاشل في حالة الخطأ
            account_repo.mark_voucher_result(
                account, 
                False, 
                f"Error: {str(e)}"
            )
        
        # وقفة بين الحسابات
        if i < len(accounts):
            time.sleep(2)
    
    logger.success(f"✅ [Stage 3 Complete] Results: {success_count} valid, {failed_count} invalid out of {len(accounts)}")
    return success_count


# ============================================================================
# المرحلة 4: إضافة عنوان (باستخدام AddressService)
# ============================================================================
def add_address_flow(batch_size: int = 1):
    """
    المرحلة 4: إضافة عنوان توصيل للحسابات المفعلة
    """
    logger.info("📍 [Stage 4] Starting Address Addition Flow")
    
    account_repo = AccountRepository()
    address_service = AddressService(account_repo=account_repo)
    token_service = TokenRefreshService(account_repo=account_repo)
    
    # استخدام الدالة الصحيحة من AddressService
    accounts = address_service.get_accounts_ready_for_address(limit=batch_size)
    
    if not accounts:
        logger.warning("⚠️ No accounts with phone numbers found ready for address")
        logger.info("💡 Tip: First add phone numbers using Stage 2")
        return
    
    logger.info(f"📊 Found {len(accounts)} accounts to add addresses")
    
    success_count = 0
    for i, account in enumerate(accounts, 1):
        print(f"\n{'='*60}")
        logger.info(f"Adding address for account {i}/{len(accounts)}: {account.email}")
        
        # التأكد من صحة التوكن
        account = token_service.ensure_valid_token(account)
        if not account:
            logger.error(f"❌ Failed to validate token for {account.email}")
            continue
        
        # إضافة العنوان
        address_id = address_service.add_address(
            account=account,
            phone=account.phone_number
        )
        
        if address_id:
            success_count += 1
            logger.success(f"✅ Address added successfully: {address_id}")
        else:
            logger.error(f"❌ Failed to add address for {account.email}")
        
        if i < len(accounts):
            time.sleep(2)
    
    logger.success(f"✅ [Stage 4 Complete] Added addresses for {success_count}/{len(accounts)} accounts")
    return success_count


# ============================================================================
# المرحلة 5: إضافة منتجات للسلة (باستخدام CartService)
# ============================================================================
def add_to_cart_flow(batch_size: int = 1):
    """
    المرحلة 5: إضافة منتجات للسلة
    """
    logger.info("🛒 [Stage 5] Starting Add to Cart Flow")
    
    account_repo = AccountRepository()
    cart_service = CartService(account_repo=account_repo)
    token_service = TokenRefreshService(account_repo=account_repo)
    
    # جلب الحسابات الجاهزة (لديها عنوان)
    accounts = cart_service.get_accounts_ready_for_cart(limit=batch_size)
    
    if not accounts:
        logger.warning("⚠️ No accounts ready for cart")
        logger.info("💡 Tip: First add addresses using Stage 4")
        return
    
    logger.info(f"📊 Found {len(accounts)} accounts to add products to cart")
    
    success_count = 0
    cart_ids = []
    
    for i, account in enumerate(accounts, 1):
        print(f"\n{'='*60}")
        logger.info(f"Adding products to cart for account {i}/{len(accounts)}: {account.email}")
        
        # التأكد من صحة التوكن
        account = token_service.ensure_valid_token(account)
        if not account:
            logger.error(f"❌ Failed to validate token for {account.email}")
            continue
        
        try:
            # إنشاء السلة باستخدام CartService
            cart_id = cart_service.create_cart(
                account=account,
                product_id="909f0288-010c-4b4c-9899-84e67c9ad38b",
                quantity=4
            )
            
            if cart_id:
                success_count += 1
                cart_ids.append(cart_id)
                logger.success(f"✅ Cart created: {cart_id}")
                
                # عرض تفاصيل السلة
                print(f"\n🛍️ Cart Details:")
                print(f"  • Product: 909f0288-010c-4b4c-9899-84e67c9ad38b")
                print(f"  • Quantity: 4")
                print(f"  • Vendor: d2e279c8-e93f-4bbd-8896-50644fbeafc9")
                print(f"  • Branch: 770726")
            else:
                logger.error(f"❌ Failed to create cart")
                
        except Exception as e:
            logger.error(f"❌ Error creating cart: {e}")
        
        if i < len(accounts):
            time.sleep(2)
    
    logger.success(f"✅ [Stage 5 Complete] Created {success_count} carts")
    return cart_ids


# ============================================================================
# المرحلة 6: تطبيق القسيمة على السلة (Apply Voucher to Cart)
# ============================================================================
def apply_voucher_to_cart_flow(batch_size: int = 1):
    """
    المرحلة 6: تطبيق القسيمة على السلة للحسابات الجاهزة
    """
    logger.info("🎫 [Stage 6] Starting Apply Voucher to Cart Flow")
    
    account_repo = AccountRepository()
    voucher_service = ApplyVoucherService(account_repo=account_repo)
    
    # جلب الحسابات الجاهزة (لديها سلة و vaild voucher)
    accounts = voucher_service.get_accounts_ready_for_voucher(limit=batch_size)
    
    if not accounts:
        logger.warning("⚠️ No accounts ready for voucher application")
        logger.info("💡 Tip: Complete stages 1-5 first")
        return
    
    logger.info(f"📊 Found {len(accounts)} accounts ready for voucher application")
    
    success_count = 0
    for i, account in enumerate(accounts, 1):
        print(f"\n{'='*70}")
        logger.info(f"Processing account {i}/{len(accounts)}: {account.email}")
        
        # عرض معلومات الحساب
        print(f"\n📋 Account Details:")
        print(f"  📧 Email: {account.email}")
        print(f"  🆔 Cart ID: {account.cart_id}")
        
        # تطبيق القسيمة على السلة
        if voucher_service.apply_voucher_to_cart(account):
            success_count += 1
            logger.success(f"✅ Voucher applied to cart successfully for account {i}")
        else:
            logger.error(f"❌ Failed to apply voucher to cart for account {i}")
        
        if i < len(accounts):
            time.sleep(2)
    
    logger.success(f"✅ [Stage 6 Complete] Applied voucher to cart for {success_count}/{len(accounts)} accounts")
    return success_count


# ============================================================================
# المرحلة 7: تنفيذ الطلب النهائي (باستخدام OrderPlacerService)
# ============================================================================
def place_order_flow(batch_size: int = 1, phone: str = None):
    """
    المرحلة 7: تنفيذ الطلب النهائي
    """
    logger.info("💰 [Stage 7] Starting Order Placement Flow")
    
    account_repo = AccountRepository()
    order_placer = OrderPlacerService(account_repo=account_repo)
    
    # استخدام الدالة الصحيحة التي تجلب الحسابات الجاهزة
    accounts = order_placer.get_accounts_ready_for_order(limit=batch_size)
    
    if not accounts:
        logger.warning("⚠️ No accounts ready for order")
        logger.info("💡 Complete stages 1-6 first")
        return
    
    logger.info(f"📊 Found {len(accounts)} accounts ready for order")
    
    for i, account in enumerate(accounts, 1):
        print(f"\n{'='*70}")
        logger.info(f"Processing account {i}/{len(accounts)}: {account.email}")
        
        # تنفيذ الطلب
        order_placer.place_order(account, phone)
        
        if i < len(accounts):
            time.sleep(3)
    
    logger.success(f"✅ [Stage 7 Complete] Processed {len(accounts)} accounts")
    return True


# ============================================================================
# المرحلة المتكاملة: تنفيذ كل المراحل على حساب واحد
# ============================================================================
def complete_single_account_flow():
    """
    تنفيذ جميع المراحل على حساب واحد
    """
    logger.info("🎯 Starting Complete Flow for Single Account")
    
    print("\n" + "="*70)
    print("📋 COMPLETE FLOW - SINGLE ACCOUNT (7 STAGES)")
    print("="*70)
    
    # المرحلة 1: إنشاء حساب
    print("\n🔹 STAGE 1: Creating Account")
    accounts_created, _ = create_accounts_flow(1)
    if accounts_created == 0:
        logger.error("❌ Failed to create account")
        return
    
    time.sleep(2)
    
    # المرحلة 2: إضافة رقم هاتف
    print("\n🔹 STAGE 2: Adding Phone Number")
    phone_added = add_phone_to_activated_accounts_flow(1)
    if phone_added == 0:
        logger.error("❌ Failed to add phone number")
        return
    
    time.sleep(2)
    
    # المرحلة 3: فحص القسيمة
    print("\n🔹 STAGE 3: Checking Voucher")
    promo = input("\n[?] Enter voucher code to check (default NEW100): ").strip() or "NEW100"
    voucher_checked = check_voucher_flow(1, promo)
    
    time.sleep(2)
    
    # المرحلة 4: إضافة عنوان
    print("\n🔹 STAGE 4: Adding Address")
    address_added = add_address_flow(1)
    if address_added == 0:
        logger.warning("⚠️ Address addition failed, but continuing...")
    
    time.sleep(2)
    
    # المرحلة 5: إضافة للسلة
    print("\n🔹 STAGE 5: Adding to Cart")
    carts = add_to_cart_flow(1)
    if not carts:
        logger.warning("⚠️ Cart creation failed, but continuing...")
    
    time.sleep(2)
    
    # المرحلة 6: تطبيق القسيمة على السلة
    print("\n🔹 STAGE 6: Applying Voucher to Cart")
    voucher_applied = apply_voucher_to_cart_flow(1)
    
    time.sleep(2)
    
    # المرحلة 7: تنفيذ الطلب
    print("\n🔹 STAGE 7: Placing Order")
    phone = input("\n[📱] Enter phone number for order: ").strip()
    order_placed = place_order_flow(1, phone)
    
    if order_placed:
        logger.success("🎉 COMPLETE FLOW SUCCESSFUL! All 7 stages completed.")
    else:
        logger.warning("⚠️ Flow completed with some issues.")


def run_complete_flow_for_multiple(count: int):
    """
    تنفيذ جميع المراحل على عدة حسابات
    """
    logger.info(f"🎯 Starting Complete Flow for {count} accounts")
    
    for i in range(1, count + 1):
        print(f"\n{'='*70}")
        logger.info(f"Processing account {i}/{count}")
        print(f"{'='*70}")
        
        # Stage 1: Create Account
        accounts_created, _ = create_accounts_flow(1)
        if accounts_created == 0:
            logger.error(f"❌ Failed to create account {i}")
            continue
        time.sleep(2)
        
        # Stage 2: Add Phone
        phone_added = add_phone_to_activated_accounts_flow(1)
        if phone_added == 0:
            logger.error(f"❌ Failed to add phone for account {i}")
            continue
        time.sleep(2)
        
        # Stage 3: Check Voucher
        check_voucher_flow(1, "NEW100")
        time.sleep(2)
        
        # Stage 4: Add Address
        add_address_flow(1)
        time.sleep(2)
        
        # Stage 5: Add to Cart
        add_to_cart_flow(1)
        time.sleep(2)
        
        # Stage 6: Apply Voucher to Cart
        apply_voucher_to_cart_flow(1)
        time.sleep(2)
        
        # Stage 7: Place Order
        place_order_flow(1)
        
        logger.success(f"✅ Account {i} completed all 7 stages")
        time.sleep(3)
    
    logger.success(f"🎉 Completed all 7 stages for {count} accounts!")


# ============================================================================
# دوال مساعدة
# ============================================================================
def add_phones_flow():
    """دالة مستقلة لإضافة أرقام هواتف للحسابات المفعلة"""
    logger.info("📱 Starting Phone Addition Flow for Activated Accounts")
    
    while True:
        try:
            count = input("\n[?] How many accounts to add phone numbers to? (0 to exit): ").strip()
            if not count.isdigit():
                logger.warning("⚠️ Please enter a valid number")
                continue
            count = int(count)
            if count == 0:
                break
            add_phone_to_activated_accounts_flow(count)
        except KeyboardInterrupt:
            logger.info("🛑 Process interrupted by user")
            break


def show_accounts_with_addresses(account_repo):
    """عرض الحسابات التي لها عناوين"""
    query = """
        SELECT id, email, phone_number, address_id 
        FROM successful_accounts_turbo 
        WHERE address_id IS NOT NULL AND address_id != ''
        LIMIT 20
    """
    rows = account_repo.execute_query(query, ())
    
    if not rows:
        logger.info("📭 No accounts with addresses found")
        return
    
    print(f"\n📋 Accounts with addresses ({len(rows)}):")
    print("-" * 80)
    print(f"{'ID':<5} {'Email':<30} {'Phone':<15} {'Address ID':<30}")
    print("-" * 80)
    
    for row in rows:
        print(f"{row.get('id', ''):<5} {row.get('email', ''):<30} {row.get('phone_number', ''):<15} {row.get('address_id', ''):<30}")
    
    print("-" * 80)


# ============================================================================
# القائمة الرئيسية ومعالجة الباراميترات
# ============================================================================
def parse_arguments():
    """تحليل باراميترات سطر الأوامر"""
    parser = argparse.ArgumentParser(
        description="Talabat Automation System - Complete Edition (7 Stages)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
أمثلة على الاستخدام:
  python main.py -1 100              # إنشاء 100 حساب
  python main.py -2 5                # إضافة أرقام هواتف لـ 5 حسابات
  python main.py -3 10 NEW100        # فحص قسيمة NEW100 على 10 حسابات
  python main.py -4 3                # إضافة عنوان لـ 3 حسابات
  python main.py -5 3                # إضافة منتجات للسلة لـ 3 حسابات
  python main.py -6 5                # تطبيق قسيمة على السلة لـ 5 حسابات
  python main.py -7 2 01001234567    # تنفيذ طلبين
  python main.py --full               # تنفيذ جميع المراحل (7) على حساب واحد
  python main.py --all 5              # تنفيذ جميع المراحل على 5 حسابات
        """
    )
    
    parser.add_argument('-1', '--stage1', metavar='COUNT', type=int, help='Stage 1: Create accounts')
    parser.add_argument('-2', '--stage2', metavar='COUNT', type=int, help='Stage 2: Add phone numbers')
    parser.add_argument('-3', '--stage3', nargs=2, metavar=('COUNT', 'CODE'), help='Stage 3: Check voucher')
    parser.add_argument('-4', '--stage4', metavar='COUNT', type=int, help='Stage 4: Add addresses')
    parser.add_argument('-5', '--stage5', metavar='COUNT', type=int, help='Stage 5: Add to cart')
    parser.add_argument('-6', '--stage6', metavar='COUNT', type=int, help='Stage 6: Apply voucher to cart')
    parser.add_argument('-7', '--stage7', nargs='+', metavar=('COUNT', 'PHONE'), help='Stage 7: Place orders')
    parser.add_argument('--full', action='store_true', help='Complete flow for single account (7 stages)')
    parser.add_argument('--all', metavar='COUNT', type=int, help='Complete all 7 stages for multiple accounts')
    
    return parser.parse_args()


def main():
    """الدالة الرئيسية"""
    
    # تحليل الباراميترات
    args = parse_arguments()
    
    # إعداد النظام
    setup_logger()
    print_banner()
    
    try:
        # تهيئة قاعدة البيانات
        logger.info("Initializing database...")
        create_tables()
        
        # تنفيذ حسب الباراميترات
        if args.stage1:
            logger.info(f"🚀 Stage 1: Creating {args.stage1} accounts")
            create_accounts_flow(args.stage1)
            
        elif args.stage2:
            logger.info(f"📱 Stage 2: Adding phone numbers to {args.stage2} accounts")
            add_phone_to_activated_accounts_flow(args.stage2)
            
        elif args.stage3:
            count, code = args.stage3
            logger.info(f"🎫 Stage 3: Checking voucher {code} on {count} accounts")
            check_voucher_flow(int(count), code.upper())
            
        elif args.stage4:
            logger.info(f"📍 Stage 4: Adding addresses for {args.stage4} accounts")
            add_address_flow(args.stage4)
            
        elif args.stage5:
            logger.info(f"🛒 Stage 5: Adding to cart for {args.stage5} accounts")
            add_to_cart_flow(args.stage5)
            
        elif args.stage6:
            logger.info(f"🎫 Stage 6: Applying voucher to cart for {args.stage6} accounts")
            apply_voucher_to_cart_flow(args.stage6)
            
        elif args.stage7:
            if len(args.stage7) == 1:
                count = int(args.stage7[0])
                phone = None
            else:
                count = int(args.stage7[0])
                phone = args.stage7[1]
            logger.info(f"💰 Stage 7: Placing {count} orders")
            place_order_flow(count, phone)
            
        elif args.full:
            logger.info("🎯 Complete flow for single account (7 stages)")
            complete_single_account_flow()
            
        elif args.all:
            logger.info(f"🎯 Complete flow for {args.all} accounts (7 stages)")
            run_complete_flow_for_multiple(args.all)
            
        else:
            # الوضع التفاعلي
            while True:
                print("\n" + "=" * 70)
                print("📋 MAIN MENU - COMPLETE EDITION (7 STAGES)")
                print("=" * 70)
                print("1. 🚀 Stage 1: Create Accounts")
                print("2. 📱 Stage 2: Add Phone Numbers")
                print("3. 🎫 Stage 3: Check Voucher")
                print("4. 📍 Stage 4: Add Address")
                print("5. 🛒 Stage 5: Add Products to Cart")
                print("6. 🎫 Stage 6: Apply Voucher to Cart")
                print("7. 💰 Stage 7: Place Order")
                print("8. 🎯 Complete Flow (All 7 Stages - Single Account)")
                print("9. 🔄 Complete Flow (All 7 Stages - Multiple Accounts)")
                print("10. 📋 Show Accounts with Addresses")
                print("11. ❌ Exit")
                print("=" * 70)
                
                choice = input("\n[?] Choose an option (1-11): ").strip()
                
                if choice == '1':
                    create_accounts_flow()
                elif choice == '2':
                    add_phones_flow()
                elif choice == '3':
                    promo = input("Enter voucher code to check (default NEW100): ").strip() or "NEW100"
                    count = input("How many accounts? ").strip()
                    check_voucher_flow(int(count) if count.isdigit() else 1, promo.upper())
                elif choice == '4':
                    add_address_flow()
                elif choice == '5':
                    count = input("How many accounts? ").strip()
                    add_to_cart_flow(int(count) if count.isdigit() else 1)
                elif choice == '6':
                    count = input("How many accounts? ").strip()
                    apply_voucher_to_cart_flow(int(count) if count.isdigit() else 1)
                elif choice == '7':
                    phone = input("Enter phone number (optional): ").strip() or None
                    count = input("How many orders? ").strip()
                    place_order_flow(int(count) if count.isdigit() else 1, phone)
                elif choice == '8':
                    complete_single_account_flow()
                elif choice == '9':
                    count = input("How many accounts to process? ").strip()
                    if count.isdigit():
                        run_complete_flow_for_multiple(int(count))
                elif choice == '10':
                    account_repo = AccountRepository()
                    show_accounts_with_addresses(account_repo)
                elif choice == '11':
                    logger.info("👋 Goodbye!")
                    break
                else:
                    logger.warning("⚠️ Invalid option, please try again")
                    
    except KeyboardInterrupt:
        logger.info("\n👋 Program terminated by user")
    except Exception as e:
        logger.error(f"💥 Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()