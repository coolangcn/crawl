import pymysql
from datetime import datetime
from typing import Dict, Optional, Any

class DBUtils:
    """数据库操作通用工具类"""
    
    def __init__(self, db_config: Dict[str, Any]):
        """
        初始化数据库工具
        
        Args:
            db_config: 数据库配置字典
        """
        self.db_config = db_config
    
    def get_connection(self):
        """获取数据库连接"""
        try:
            conn = pymysql.connect(**self.db_config)
            return conn
        except Exception as e:
            print(f"❌ 数据库连接失败: {e}")
            return None
    
    def insert_spider_data(self, data: Dict[str, Any]) -> bool:
        """
        插入爬虫数据到数据库
        
        Args:
            data: 爬虫数据字典
            
        Returns:
            bool: 插入是否成功
        """
        conn = self.get_connection()
        if not conn:
            return False
        
        try:
            with conn.cursor() as cursor:
                sql = """
                INSERT INTO spider_data (
                    title, date, url, category, secondary_category, 
                    page_no, content_plain, content_rich, status, 
                    remark, pdf_filename, pdf_path, create_by, create_time
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
                """
                cursor.execute(sql, (
                    data.get('title'),
                    data.get('date'),
                    data.get('url'),
                    data.get('category'),
                    data.get('secondary_category'),
                    data.get('page_no'),
                    data.get('content_plain'),
                    data.get('content_rich'),
                    data.get('status'),
                    data.get('remark'),
                    data.get('pdf_filename'),
                    data.get('pdf_path'),
                    data.get('create_by'),
                    data.get('create_time')
                ))
            conn.commit()
            return True
        except Exception as e:
            print(f"❌ 数据库插入失败: {e}")
            conn.rollback()
            return False
        finally:
            if conn:
                conn.close()
    
    def update_spider_data(self, data_id: int, data: Dict[str, Any]) -> bool:
        """
        更新爬虫数据
        
        Args:
            data_id: 数据ID
            data: 更新的数据字典
            
        Returns:
            bool: 更新是否成功
        """
        conn = self.get_connection()
        if not conn:
            return False
        
        try:
            with conn.cursor() as cursor:
                # 构建更新语句
                update_fields = []
                update_values = []
                
                for key, value in data.items():
                    if key != 'id':
                        update_fields.append(f"{key} = %s")
                        update_values.append(value)
                
                # 添加更新时间
                update_fields.append("update_time = %s")
                update_values.append(datetime.now())
                
                # 添加ID条件
                update_values.append(data_id)
                
                sql = f"""
                UPDATE spider_data 
                SET {', '.join(update_fields)} 
                WHERE id = %s
                """
                
                cursor.execute(sql, update_values)
            conn.commit()
            return True
        except Exception as e:
            print(f"❌ 数据库更新失败: {e}")
            conn.rollback()
            return False
        finally:
            if conn:
                conn.close()
    
    def get_spider_data(self, data_id: int) -> Optional[Dict[str, Any]]:
        """
        获取爬虫数据
        
        Args:
            data_id: 数据ID
            
        Returns:
            Dict[str, Any]: 数据字典，失败返回None
        """
        conn = self.get_connection()
        if not conn:
            return None
        
        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                sql = "SELECT * FROM spider_data WHERE id = %s"
                cursor.execute(sql, (data_id,))
                result = cursor.fetchone()
                return result
        except Exception as e:
            print(f"❌ 数据库查询失败: {e}")
            return None
        finally:
            if conn:
                conn.close()
    
    def get_spider_data_count(self, **conditions) -> int:
        """
        获取爬虫数据数量
        
        Args:
            **conditions: 查询条件
            
        Returns:
            int: 数据数量
        """
        conn = self.get_connection()
        if not conn:
            return 0
        
        try:
            with conn.cursor() as cursor:
                sql = "SELECT COUNT(*) FROM spider_data"
                
                # 构建条件
                if conditions:
                    where_clauses = []
                    values = []
                    
                    for key, value in conditions.items():
                        where_clauses.append(f"{key} = %s")
                        values.append(value)
                    
                    sql += f" WHERE {', '.join(where_clauses)}"
                    cursor.execute(sql, values)
                else:
                    cursor.execute(sql)
                
                result = cursor.fetchone()
                return result[0] if result else 0
        except Exception as e:
            print(f"❌ 数据库计数失败: {e}")
            return 0
        finally:
            if conn:
                conn.close()

# 默认数据库配置
DEFAULT_DB_CONFIG = {
    'host': '172.17.4.74',
    'port': 3306,
    'user': 'root',
    'password': 'Jsjf@0416',
    'database': 'tfsp-single-test',
    'charset': 'utf8mb4'
}

# 默认实例
db_utils = DBUtils(DEFAULT_DB_CONFIG)

if __name__ == "__main__":
    # 测试数据库连接
    print("🔍 测试数据库连接...")
    conn = db_utils.get_connection()
    if conn:
        print("✅ 数据库连接成功!")
        conn.close()
    else:
        print("❌ 数据库连接失败!")
    
    # 测试插入数据
    print("\n🔍 测试插入数据...")
    test_data = {
        'title': '测试数据',
        'date': datetime.now().date(),
        'url': 'http://test.com/test.pdf',
        'category': '测试分类',
        'secondary_category': '测试子分类',
        'page_no': 1,
        'content_plain': '测试纯文本内容',
        'content_rich': '<p>测试富文本内容</p>',
        'status': 0,
        'remark': '测试备注',
        'pdf_filename': 'test.pdf',
        'pdf_path': './test.pdf',
        'create_by': 'test',
        'create_time': datetime.now()
    }
    
    result = db_utils.insert_spider_data(test_data)
    if result:
        print("✅ 数据插入成功!")
    else:
        print("❌ 数据插入失败!")
    
    # 测试数据计数
    print("\n🔍 测试数据计数...")
    count = db_utils.get_spider_data_count()
    print(f"✅ 表中共有 {count} 条数据!")
