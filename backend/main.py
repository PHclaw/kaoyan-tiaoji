"""
考研调剂信息聚合平台 - 后端 API
FastAPI + SQLAlchemy + APScheduler
"""
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, date
from sqlalchemy import create_engine, Column, Integer, String, Date, DateTime, Text, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import asyncio
import httpx
from bs4 import BeautifulSoup
import re

# 配置
DATABASE_URL = "sqlite:///./kaoyan.db"

# 数据库
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# 数据模型
class AdjustmentInfo(Base):
    """调剂信息表"""
    __tablename__ = "adjustments"
    
    id = Column(Integer, primary_key=True, index=True)
    school = Column(String(100), nullable=False, index=True)
    school_level = Column(String(20))  # 985/211/双一流/普本
    major = Column(String(100), nullable=False, index=True)
    major_code = Column(String(20))
    quota = Column(Integer)
    deadline = Column(Date)
    contact = Column(String(200))
    requirements = Column(Text)
    source_url = Column(String(500))
    published_at = Column(Date)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Subscription(Base):
    """订阅表"""
    __tablename__ = "subscriptions"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(100), nullable=False)
    major = Column(String(100))
    school_level = Column(String(20))
    keywords = Column(String(200))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

# 创建表
Base.metadata.create_all(bind=engine)

# Pydantic 模型
class AdjustmentCreate(BaseModel):
    school: str
    school_level: Optional[str] = None
    major: str
    major_code: Optional[str] = None
    quota: Optional[int] = None
    deadline: Optional[date] = None
    contact: Optional[str] = None
    requirements: Optional[str] = None
    source_url: Optional[str] = None
    published_at: Optional[date] = None

class AdjustmentResponse(BaseModel):
    id: int
    school: str
    school_level: Optional[str]
    major: str
    major_code: Optional[str]
    quota: Optional[int]
    deadline: Optional[date]
    contact: Optional[str]
    requirements: Optional[str]
    source_url: Optional[str]
    published_at: Optional[date]
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

class SubscriptionCreate(BaseModel):
    email: str
    major: Optional[str] = None
    school_level: Optional[str] = None
    keywords: Optional[str] = None

class SubscriptionResponse(BaseModel):
    id: int
    email: str
    major: Optional[str]
    school_level: Optional[str]
    keywords: Optional[str]
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

# FastAPI 应用
app = FastAPI(
    title="考研调剂信息聚合",
    description="聚合全国高校考研调剂信息",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 依赖
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ============ API 端点 ============

@app.get("/")
async def root():
    return {"message": "考研调剂信息聚合 API", "docs": "/docs"}

@app.get("/api/adjustments", response_model=List[AdjustmentResponse])
async def list_adjustments(
    school: Optional[str] = Query(None, description="学校名称筛选"),
    major: Optional[str] = Query(None, description="专业名称筛选"),
    school_level: Optional[str] = Query(None, description="学校层次：985/211/双一流/普本"),
    keyword: Optional[str] = Query(None, description="关键词搜索"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db = Query(None)
):
    """获取调剂信息列表"""
    from sqlalchemy.orm import Session
    db: Session = next(get_db())
    
    query = db.query(AdjustmentInfo).filter(AdjustmentInfo.is_active == True)
    
    if school:
        query = query.filter(AdjustmentInfo.school.contains(school))
    if major:
        query = query.filter(AdjustmentInfo.major.contains(major))
    if school_level:
        query = query.filter(AdjustmentInfo.school_level == school_level)
    if keyword:
        query = query.filter(
            (AdjustmentInfo.school.contains(keyword)) |
            (AdjustmentInfo.major.contains(keyword)) |
            (AdjustmentInfo.requirements.contains(keyword))
        )
    
    query = query.order_by(AdjustmentInfo.created_at.desc())
    return query.offset(offset).limit(limit).all()

@app.get("/api/adjustments/{id}", response_model=AdjustmentResponse)
async def get_adjustment(id: int):
    """获取单条调剂信息"""
    db = next(get_db())
    item = db.query(AdjustmentInfo).filter(AdjustmentInfo.id == id).first()
    if not item:
        raise HTTPException(status_code=404, detail="调剂信息不存在")
    return item

@app.get("/api/schools")
async def list_schools():
    """获取学校列表（去重）"""
    db = next(get_db())
    schools = db.query(AdjustmentInfo.school, AdjustmentInfo.school_level).distinct().all()
    return [{"school": s[0], "school_level": s[1]} for s in schools if s[0]]

@app.get("/api/majors")
async def list_majors():
    """获取专业列表（去重）"""
    db = next(get_db())
    majors = db.query(AdjustmentInfo.major).distinct().all()
    return [m[0] for m in majors if m[0]]

@app.post("/api/subscriptions", response_model=SubscriptionResponse)
async def create_subscription(sub: SubscriptionCreate):
    """创建订阅"""
    db = next(get_db())
    subscription = Subscription(**sub.model_dump())
    db.add(subscription)
    db.commit()
    db.refresh(subscription)
    return subscription

@app.get("/api/subscriptions", response_model=List[SubscriptionResponse])
async def list_subscriptions(email: Optional[str] = None):
    """获取订阅列表"""
    db = next(get_db())
    query = db.query(Subscription).filter(Subscription.is_active == True)
    if email:
        query = query.filter(Subscription.email == email)
    return query.all()

@app.delete("/api/subscriptions/{id}")
async def delete_subscription(id: int):
    """取消订阅"""
    db = next(get_db())
    sub = db.query(Subscription).filter(Subscription.id == id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="订阅不存在")
    sub.is_active = False
    db.commit()
    return {"message": "订阅已取消"}

@app.get("/api/stats")
async def get_stats():
    """获取统计信息"""
    db = next(get_db())
    total = db.query(AdjustmentInfo).filter(AdjustmentInfo.is_active == True).count()
    schools = db.query(AdjustmentInfo.school).distinct().count()
    majors = db.query(AdjustmentInfo.major).distinct().count()
    subscriptions = db.query(Subscription).filter(Subscription.is_active == True).count()
    
    by_level = {}
    for level in ["985", "211", "双一流", "普本"]:
        count = db.query(AdjustmentInfo).filter(
            AdjustmentInfo.is_active == True,
            AdjustmentInfo.school_level == level
        ).count()
        by_level[level] = count
    
    return {
        "total_adjustments": total,
        "total_schools": schools,
        "total_majors": majors,
        "total_subscriptions": subscriptions,
        "by_school_level": by_level,
        "last_updated": datetime.utcnow().isoformat()
    }

# ============ 爬虫服务 ============

# 学校配置（研究生院官网）
SCHOOLS_CONFIG = [
    {"name": "北京大学", "level": "985", "url": "https://grs.pku.edu.cn/tzgg/yzkjzx.htm"},
    {"name": "清华大学", "level": "985", "url": "https://yz.tsinghua.edu.cn/info/1003/1565.htm"},
    {"name": "复旦大学", "level": "985", "url": "https://gsao.fudan.edu.cn/15079/list.htm"},
    {"name": "上海交通大学", "level": "985", "url": "https://yzb.sjtu.edu.cn/zsjz/ssszs.htm"},
    {"name": "浙江大学", "level": "985", "url": "http://www.grs.zju.edu.cn/yjszs/28100/list.htm"},
    {"name": "南京大学", "level": "985", "url": "https://yzb.nju.edu.cn/main.htm"},
    {"name": "中国科学技术大学", "level": "985", "url": "https://yz.ustc.edu.cn/"},
    {"name": "武汉大学", "level": "985", "url": "https://gs.whu.edu.cn/tzgg.htm"},
    {"name": "华中科技大学", "level": "985", "url": "http://gs.hust.edu.cn/info/1052/5269.htm"},
    {"name": "中山大学", "level": "985", "url": "https://graduate.sysu.edu.cn/zsw-zs/cat/133"},
]

async def fetch_adjustment_info(school_config: dict) -> List[dict]:
    """抓取单所学校调剂信息"""
    results = []
    try:
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            resp = await client.get(school_config["url"])
            resp.raise_for_status()
            
            soup = BeautifulSoup(resp.text, "html.parser")
            
            # 通用调剂信息识别（标题含"调剂"关键词）
            links = soup.find_all("a", href=True)
            for link in links:
                title = link.get_text(strip=True)
                href = link["href"]
                
                # 调剂关键词匹配
                if any(kw in title for kw in ["调剂", "复试", "招生", "缺额"]):
                    # 补全相对链接
                    if href.startswith("/"):
                        from urllib.parse import urljoin
                        href = urljoin(school_config["url"], href)
                    
                    results.append({
                        "school": school_config["name"],
                        "school_level": school_config["level"],
                        "major": "待解析",
                        "source_url": href,
                        "published_at": date.today(),
                    })
    except Exception as e:
        print(f"[爬虫错误] {school_config['name']}: {e}")
    
    return results

async def scrape_all_schools():
    """抓取所有学校"""
    print(f"[爬虫开始] {datetime.now()}")
    all_results = []
    
    tasks = [fetch_adjustment_info(school) for school in SCHOOLS_CONFIG]
    results = await asyncio.gather(*tasks)
    
    for school_results in results:
        all_results.extend(school_results)
    
    # 存入数据库（去重）
    db = next(get_db())
    for item in all_results:
        existing = db.query(AdjustmentInfo).filter(
            AdjustmentInfo.source_url == item["source_url"]
        ).first()
        
        if not existing:
            record = AdjustmentInfo(**item)
            db.add(record)
    
    db.commit()
    print(f"[爬虫完成] 共抓取 {len(all_results)} 条信息")
    return len(all_results)

# ============ 定时任务 ============

scheduler = AsyncIOScheduler()

@app.on_event("startup")
async def startup_event():
    """启动定时任务"""
    scheduler.add_job(scrape_all_schools, "interval", hours=1)
    scheduler.start()
    print("[定时任务] 已启动，每小时抓取一次")

@app.on_event("shutdown")
async def shutdown_event():
    scheduler.shutdown()

@app.post("/api/scrape")
async def manual_scrape():
    """手动触发抓取"""
    count = await scrape_all_schools()
    return {"message": f"抓取完成，共 {count} 条新信息"}

# ============ 测试数据 ============

@app.post("/api/seed")
async def seed_test_data():
    """填充测试数据"""
    db = next(get_db())
    
    test_data = [
        {
            "school": "北京大学",
            "school_level": "985",
            "major": "计算机科学与技术",
            "major_code": "081200",
            "quota": 3,
            "deadline": date(2026, 4, 15),
            "contact": "研招办 010-62751354",
            "requirements": "本科为计算机相关专业，英语六级425分以上",
            "source_url": "https://grs.pku.edu.cn/example",
            "published_at": date(2026, 4, 8),
        },
        {
            "school": "浙江大学",
            "school_level": "985",
            "major": "软件工程",
            "major_code": "083500",
            "quota": 5,
            "deadline": date(2026, 4, 18),
            "contact": "软件学院 0571-87952147",
            "requirements": "本科为软件工程或计算机专业，有项目经验优先",
            "source_url": "https://grs.zju.edu.cn/example",
            "published_at": date(2026, 4, 7),
        },
        {
            "school": "武汉大学",
            "school_level": "985",
            "major": "电子信息",
            "major_code": "085400",
            "quota": 8,
            "deadline": date(2026, 4, 20),
            "contact": "电子信息学院 027-68778716",
            "requirements": "本科专业相关，初试成绩达到A区线",
            "source_url": "https://gs.whu.edu.cn/example",
            "published_at": date(2026, 4, 8),
        },
        {
            "school": "华中科技大学",
            "school_level": "985",
            "major": "人工智能",
            "major_code": "0811Z1",
            "quota": 4,
            "deadline": date(2026, 4, 16),
            "contact": "人工智能与自动化学院 027-87558776",
            "requirements": "本科为自动化、计算机、数学等专业",
            "source_url": "https://gs.hust.edu.cn/example",
            "published_at": date(2026, 4, 6),
        },
        {
            "school": "南京大学",
            "school_level": "985",
            "major": "网络空间安全",
            "major_code": "083900",
            "quota": 6,
            "deadline": date(2026, 4, 17),
            "contact": "网络安全学院 025-89683001",
            "requirements": "本科为信息安全相关专业",
            "source_url": "https://yzb.nju.edu.cn/example",
            "published_at": date(2026, 4, 8),
        },
        {
            "school": "上海交通大学",
            "school_level": "985",
            "major": "计算机技术",
            "major_code": "085404",
            "quota": 2,
            "deadline": date(2026, 4, 14),
            "contact": "电子信息与电气工程学院 021-34207508",
            "requirements": "本科为计算机相关专业，初试数学一",
            "source_url": "https://yzb.sjtu.edu.cn/example",
            "published_at": date(2026, 4, 7),
        },
        {
            "school": "中山大学",
            "school_level": "985",
            "major": "数据科学",
            "major_code": "0714Z1",
            "quota": 7,
            "deadline": date(2026, 4, 19),
            "contact": "数据科学与计算机学院 020-39943200",
            "requirements": "本科为统计学、计算机、数学等专业",
            "source_url": "https://graduate.sysu.edu.cn/example",
            "published_at": date(2026, 4, 8),
        },
        {
            "school": "复旦大学",
            "school_level": "985",
            "major": "信息安全",
            "major_code": "083900",
            "quota": 3,
            "deadline": date(2026, 4, 15),
            "contact": "计算机科学技术学院 021-65642230",
            "requirements": "本科为信息安全或相关专业",
            "source_url": "https://gsao.fudan.edu.cn/example",
            "published_at": date(2026, 4, 6),
        },
        {
            "school": "北京航空航天大学",
            "school_level": "985",
            "major": "软件工程",
            "major_code": "083500",
            "quota": 5,
            "deadline": date(2026, 4, 16),
            "contact": "软件学院 010-82338833",
            "requirements": "本科为软件工程相关专业",
            "source_url": "https://scse.buaa.edu.cn/example",
            "published_at": date(2026, 4, 7),
        },
        {
            "school": "哈尔滨工业大学",
            "school_level": "985",
            "major": "计算机科学与技术",
            "major_code": "081200",
            "quota": 4,
            "deadline": date(2026, 4, 17),
            "contact": "计算机学院 0451-86413309",
            "requirements": "本科为计算机相关专业，有科研经历优先",
            "source_url": "https://hit.edu.cn/example",
            "published_at": date(2026, 4, 8),
        },
        {
            "school": "中国科学技术大学",
            "school_level": "985",
            "major": "电子信息",
            "major_code": "085400",
            "quota": 6,
            "deadline": date(2026, 4, 18),
            "contact": "信息科学技术学院 0551-63606854",
            "requirements": "本科为电子信息相关专业",
            "source_url": "https://yz.ustc.edu.cn/example",
            "published_at": date(2026, 4, 7),
        },
        {
            "school": "西安交通大学",
            "school_level": "985",
            "major": "控制科学与工程",
            "major_code": "081100",
            "quota": 3,
            "deadline": date(2026, 4, 15),
            "contact": "电子与信息学部 029-82668414",
            "requirements": "本科为自动化相关专业",
            "source_url": "https://gs.xjtu.edu.cn/example",
            "published_at": date(2026, 4, 6),
        },
    ]
    
    for data in test_data:
        existing = db.query(AdjustmentInfo).filter(
            AdjustmentInfo.source_url == data["source_url"]
        ).first()
        if not existing:
            record = AdjustmentInfo(**data)
            db.add(record)
    
    db.commit()
    
    return {"message": f"已填充 {len(test_data)} 条测试数据"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8010)
