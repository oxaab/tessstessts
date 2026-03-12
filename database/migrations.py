from database.connection import db
from loguru import logger
from config.constants import DatabaseTables

def create_tables():
    """إنشاء جميع جداول قاعدة البيانات"""
    
    base_schema = """
        id INT AUTO_INCREMENT PRIMARY KEY,
        email VARCHAR(255),
        password VARCHAR(255),
        brand VARCHAR(50),
        model VARCHAR(50),
        os_version VARCHAR(20),
        x_device_id VARCHAR(50),
        perseus_session_id VARCHAR(100), 
        perseus_client_id VARCHAR(100),  
        braze_id VARCHAR(100),
        access_token TEXT,
        headers JSON,
        voucher_response TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    """
    
    order_schema = """
        id INT AUTO_INCREMENT PRIMARY KEY,
        email VARCHAR(255),
        password VARCHAR(255),
        brand VARCHAR(50),
        model VARCHAR(50),
        os_version VARCHAR(20),
        x_device_id VARCHAR(50),
        perseus_session_id VARCHAR(100), 
        perseus_client_id VARCHAR(100),  
        braze_id VARCHAR(100),
        access_token TEXT,
        headers JSON,
        voucher_response TEXT,
        order_status_code INT,
        final_order_response TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    """
    
    tables = {
        DatabaseTables.ACCOUNTS: base_schema,
        DatabaseTables.SUCCESSFUL_ACCOUNTS: base_schema,
        DatabaseTables.FAILED_ACCOUNTS: base_schema,
        DatabaseTables.COMPLETED_ORDERS: order_schema,
        DatabaseTables.FAILED_ORDERS: order_schema,
    }
    
    try:
        with db.get_cursor(dictionary=False) as cursor:
            for table_name, schema in tables.items():
                cursor.execute(
                    f"CREATE TABLE IF NOT EXISTS {table_name} ({schema}) "
                    f"ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
                )
                logger.info(f"✅ Table {table_name} ready")
        
        logger.success("🎉 All database tables initialized successfully")
        
    except Exception as e:
        logger.error(f"❌ Failed to create tables: {e}")
        raise