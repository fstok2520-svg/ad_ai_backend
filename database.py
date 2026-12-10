import os
from sqlalchemy import create_engine , event
from sqlalchemy.orm import sessionmaker, declarative_base #المكتبة يلي لح نرث منها الجداول في models.py
from dotenv import load_dotenv

load_dotenv() 
DATABASE_URL = os.getenv ("DATABASE_URL", "sqlite:///./ad_studio_pro.db") #هنا حددنا رابط قاعدة البيانات يلي لح نستخدمها 

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {} #كل طباخ بيلتزم بخيطو 
engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
)
#لمنع قبول اي ملفات يتيمة ومراقبة الاتصال مع قاعدة البيانات 
if DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()
        
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()#بتاخد الطلب وتمشيه عبر المسار يلي حددناه عن طريق yield db  
    try:
        yield db
    finally: #سوف يتم اغلاق الطلب بعد ما يخلص من استخدام قاعدة البيانات 
        db.close()