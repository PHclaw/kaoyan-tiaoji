# 考研调剂信息聚合平台

<div align="center">

**一站式考研调剂信息聚合服务**

聚合全国高校调剂信息 | 智能筛选 | 订阅通知

[在线演示](#) | [快速开始](#快速开始) | [功能特性](#功能特性)

</div>

---

## 项目背景

考研调剂信息分散在各大高校研究生院官网，查询困难、信息滞后。本平台自动聚合全国调剂信息，帮助考生快速找到调剂机会。

## 功能特性

### 核心功能
- 📊 **信息聚合** - 自动抓取全国高校调剂公告
- 🔍 **智能筛选** - 按专业、地区、学校层次筛选
- 🔔 **订阅通知** - 新信息推送邮件/Webhook
- 📱 **移动适配** - 响应式设计，手机随时查看

### 信息来源
- 985/211 高校研究生院官网
- 教育部调剂系统公告
- 省级教育考试院
- 各高校研招办公众号（计划中）

### 数据维度
- 学校名称、层次（985/211/双一流/普本）
- 专业名称、专业代码
- 调剂名额、联系方式
- 截止时间、备注要求
- 原文链接

## 快速开始

### 环境要求
- Python 3.9+
- Node.js 18+（可选，仅前端开发）

### 后端启动

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
# 编辑 .env 填入配置
python main.py
```

### 前端启动

```bash
cd frontend
npx serve .
# 或直接打开 index.html
```

### Docker 部署

```bash
docker-compose up -d
```

## 技术架构

```
├── backend/           # FastAPI 后端
│   ├── api/          # API 路由
│   ├── models/       # 数据模型
│   ├── services/     # 爬虫服务
│   └── scheduler/    # 定时任务
├── frontend/          # React 前端
└── scraper/          # 爬虫脚本
```

## API 文档

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/adjustments` | GET | 获取调剂信息列表 |
| `/api/adjustments/{id}` | GET | 获取单条调剂详情 |
| `/api/schools` | GET | 获取学校列表 |
| `/api/majors` | GET | 获取专业列表 |
| `/api/subscriptions` | POST | 创建订阅 |
| `/api/subscriptions` | GET | 获取订阅列表 |

## 调剂信息示例

```json
{
  "id": 1,
  "school": "北京大学",
  "school_level": "985",
  "major": "计算机科学与技术",
  "major_code": "081200",
  "quota": 5,
  "deadline": "2026-04-15",
  "contact": "研招办 010-62751354",
  "requirements": "本科为计算机相关专业，英语六级",
  "source_url": "https://...",
  "published_at": "2026-04-08",
  "created_at": "2026-04-08T10:00:00Z"
}
```

## 法律声明

- 本平台仅聚合公开信息，不对其真实性负责
- 所有信息均来自高校官网，版权归原发布单位所有
- 请以高校官方渠道信息为准

## 贡献

欢迎提交 Issue 和 Pull Request：
- 新增信息源
- 修复爬虫问题
- 功能改进

## License

MIT
