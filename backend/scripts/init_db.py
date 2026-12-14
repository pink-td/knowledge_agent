"""
数据库初始化脚本
创建表结构
"""

import sys
import os

# 添加父目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine
from storage.models import Base, create_tables
from config.settings import settings


def init_database():
    """初始化数据库"""
    print(f"连接数据库: {settings.DATABASE_URL}")
    
    engine = create_engine(settings.DATABASE_URL)
    
    print("创建表结构...")
    create_tables(engine)
    
    print("数据库初始化完成！")
    
    # 验证表是否创建成功
    from sqlalchemy import inspect
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    print(f"已创建的表: {tables}")


if __name__ == "__main__":
    init_database()