# CMDBWork v2.0 — 现代化运维资产与监控管理平台

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.2%20LTS-092E20?logo=django&logoColor=white)
![ECharts](https://img.shields.io/badge/ECharts-5.5-AA344D?logo=apacheecharts&logoColor=white)
![Paramiko](https://img.shields.io/badge/SSH-Paramiko-06B6D4)
![Archive](https://img.shields.io/badge/2017%20Archive-v1.0--2017-6366F1)

> **From 2017 to 2026**：本项目始于 2017 年春节初学 Python 2.7 + Django 1.8 时手写的 CMDB 练手项目，如今已全面重塑升级为基于 **Python 3.11+ & Django 5.2** 的现代化深色运维控制台。
> 2017 年原始学习归档已永久保留在 Git Tag [`v1.0-2017`](https://github.com/tonyklose1984/CMDBWork/releases/tag/v1.0-2017) 中，见证一路折腾成长的起点。

![CMDBWork v2.0 运维总览大屏](docs/screenshots/dashboard.png)

---

## 🖼️ 界面与核心功能演示

### 1. 运维总览大屏 (`/`)
- **实时 KPI 指标卡**：聚合展示纳管主机总数、在线/告警/维护状态分布、集群健康率、平均 CPU / 内存 / 磁盘占用以及今日审计与 SSH 执行统计。
- **ECharts 5 双图表联动**：集群近 20 个采样窗口的 CPU / 内存 / 磁盘负载趋势面积图 + 资产环境分布环图（生产 / 预发 / 开发 / 本机）。
- **实时负载排行 & 审计动态**：自动按 CPU 负载排序定位热点主机，右侧同步展示最新操作审计流；顶部支持**「一键采集本机」**，立刻将当前运行机器纳入监控。

### 2. 服务器资产清单 (`/servers/`)
![服务器资产清单](docs/screenshots/servers.png)
- 支持**完整增删改查**、按主机名/IP/系统/机房/标签模糊搜索、按所属环境与运行状态组合筛选。
- 每行直观展示实时 CPU / 内存迷你进度条（按阈值绿/黄/红自动变色）、自定义标签、最近心跳时间，支持**一键导出 CSV 资产清单**。

### 3. 主机详情与多维性能监控 (`/servers/<id>/`)
![主机详情与多维 ECharts 性能监控](docs/screenshots/server-detail.png)
- **完整硬件档案**：呈现操作系统、内核版本、机型架构、CPU 型号与逻辑核数、内存与磁盘规格、MAC 地址与运维备注。
- **ECharts 多维趋势图**：同屏对比 CPU、内存、磁盘历史曲线，支持 **3 种采样模式**——本机 `psutil` 实时采样、远端 Linux SSH (`vmstat + free + df`) 实时采样、以及演示节点模拟采样。
- **Fernet 加密 SSH 凭据库**：支持密码与私钥两种认证方式，明文凭据经 Fernet 对称加密落库、仅在服务端执行时解密，永不下发至前端。

### 4. Web 远程终端 (`/shell/`)
![Web 远程终端](docs/screenshots/web-shell.png)
- 致敬 2017 原版黑底绿字终端风格并全面升级：支持在**「托管加密凭据直连」**与**「临时手动连接」**间一键切换。
- 内置常用运维巡检快捷指令胶囊（`uname -a`、`uptime`、`df -h`、`free -h`、`ss -tulnp`、`ps aux`），支持 `stdout` / `stderr` 分色展示、退出码与耗时统计，右侧同步展示 SSH 审计历史。

### 5. 全链路操作审计日志 (`/logs/`)
![全链路操作审计日志](docs/screenshots/audit-logs.png)
- 自动记录**登录/登出、资产增删改、SSH 远程命令及完整输出、Agent 心跳采集、用户角色与 Token 变更**。
- 支持按分类、级别、执行结果与关键词多维检索，支持折叠展开命令执行详情，以及 **CSV / JSON 一键导出**。

---

## 🏗️ 系统架构

```mermaid
flowchart LR
    Agent["跨平台 Python 3 Agent<br/>getInfo.py (Win/Linux/macOS)"] -->|POST JSON + Bearer Token| API["CMDBWork REST API<br/>/api/v1/*"]
    Browser["运维人员浏览器<br/>Dark Ops UI + ECharts 5"] -->|Session + CSRF| Django["Django 5.2 核心服务<br/>RBAC / Asset / Shell / Log"]
    API --> Django
    Django -->|Paramiko SSH<br/>Fernet 解密凭据| Remote["目标 Linux 服务器集群"]
    Django -->|psutil 本机采集| Local["本地工作站节点"]
    Django --> DB[("SQLite / 关系型数据库<br/>资产 · 时序指标 · 加密凭据 · 审计日志")]
```

---

## ✨ v1.0 (2017) → v2.0 升级演变对照

| 维度 | v1.0 (2017 怀旧原版) | v2.0 (现代重构版) |
| --- | --- | --- |
| **运行栈** | Python 2.7.13 + Django 1.8.16 | **Python 3.11+ + Django 5.2 LTS** |
| **认证与安全** | 自写 MD5（16位字段）、注释掉 CSRF、SSH 密码明文入库 | **Django `AbstractUser` + PBKDF2 哈希 + CSRF 全开启 + Fernet 加密 SSH 凭据 + Bearer API Token** |
| **权限体系** | 仅展示用户表（直接显示密码列） | **三级 RBAC 角色（超级管理员 / 运维工程师 / 只读访客）+ 运维组管理** |
| **采集 Agent** | 仅 CentOS 7 + 写死网卡 `eno16777736` (`urllib2`) | **跨平台 Python 3 Agent (`getInfo.py`)**，原生支持 Windows / Linux / macOS、智能局域网 IP 识别、智能 Upsert、守护周期上报 |
| **资产管理** | 仅列表查看，「添加服务器」为 `alert` 占位 | **完整 CRUD、多维筛选、标签、本机一键采集、CSV 导出** |
| **监控图表** | 写死 `serverId=1` 且 X 轴误绑 CPU 值 | **ECharts 5 多维曲线（CPU/内存/磁盘）+ 集群总览大屏 + 环境分布环图** |
| **远程终端** | 简易表单提交命令 | **Web Remote Shell**（托管加密凭据 + 手动连接 + 快捷巡检 + 分色输出与耗时） |
| **审计日志** | 未实现 | **全链路自动审计闭环** + 筛选/展开输出详情/CSV & JSON 导出 |
| **工程规范** | 含 `.idea` / `.pyc` / `db.sqlite3` | 清理全部历史垃圾文件，补齐 `.gitignore`、`requirements.txt`、`.env.example` 与 13 项自动化测试 |

---

## 🚀 快速启动（本地体验）

### 1. 克隆仓库并安装依赖

```bash
git clone https://github.com/tonyklose1984/CMDBWork.git
cd CMDBWork

# 创建并激活 Python 3.11+ 虚拟环境
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 2. 初始化数据库与演示集群

```bash
python manage.py migrate
python manage.py seed_cmdb
```

`seed_cmdb` 命令支持幂等重复执行，会自动完成：
1. 初始化三类角色的演示账号（登录页支持一键填充）：

| 角色 | 用户名 | 默认密码 | 权限范围 |
| --- | --- | --- | --- |
| **超级管理员** | `admin` | `Admin@123456` | 全模块读写、用户/角色/运维组管理、Django Admin |
| **运维工程师** | `tony_ops` | `Ops@123456` | 资产增删改、SSH 终端执行、指标采样、Token 管理 |
| **只读访客** | `guest` | `Guest@123456` | 查看大屏、资产列表与审计日志，禁止写操作与 SSH 执行 |

2. 实时采集**当前运行电脑的真实硬件与负载指标**作为本机节点入库；
3. 生成 5 台模拟企业集群主机（生产/预发/开发）、20 组历史监控曲线、示例加密凭据及默认 API Token。

### 3. 启动运维控制台

```bash
python manage.py runserver 8000
```

浏览器打开 **http://127.0.0.1:8000/** 即可登录体验！

---

## 🛰️ 跨平台采集 Agent (`getInfo.py`)

保留了 2017 年经典的 `getInfo.py` 文件名，底层重构为兼容 **Windows / Linux / macOS** 的 Python 3 采集 Agent：

```bash
# 1. 本地试运行，仅打印采集到的硬件配置与实时负载 JSON（不上报）
python getInfo.py --dry-run

# 2. 单次采集并上报到 CMDBWork（Token 可在 Web「API 与 Agent 中心」一键复制）
python getInfo.py --server http://127.0.0.1:8000 --token <YOUR_API_TOKEN>

# 3. 守护进程模式：每 30 秒持续心跳上报生产服务器
python getInfo.py --server http://127.0.0.1:8000 --token <YOUR_API_TOKEN> --env prod --region 华东机房 --tags nginx,core --interval 30
```

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `--server` | `http://127.0.0.1:8000` | CMDBWork 服务端地址（也可通过 `CMDB_SERVER_URL` 环境变量指定） |
| `--token` | 空 | API Token（也可通过 `CMDB_AGENT_TOKEN` 环境变量指定） |
| `--env` | `local` | 主机环境：`prod` / `staging` / `dev` / `local` |
| `--region` | `本地工作站` | 所属机房或区域标识 |
| `--tags` | `agent,auto` | 逗号分隔的主机业务标签 |
| `--interval` | `0` | 上报间隔秒数，`0` 为单次上报，`>0` 为持续心跳守护模式 |
| `--dry-run` | `False` | 仅采集并打印 JSON，不向服务端发送请求 |

---

## 🔌 REST API 接口一览

| 方法 | 端点路径 | 鉴权方式 | 功能说明 |
| --- | --- | --- | --- |
| `POST` | `/api/v1/agent/report` | Bearer Token / Session | 接收 Agent JSON（兼容 2017 表单格式），按 MAC/IP 智能 Upsert 资产并写入监控点 |
| `GET` | `/api/v1/servers/` | Bearer Token / Session | 获取全部纳管服务器资产及最新一次 CPU/内存/磁盘指标 |
| `GET` | `/api/v1/servers/<id>/metrics/` | Session | 获取单机按时间正序排列的时序监控数据（供 ECharts 渲染） |
| `POST` | `/api/v1/servers/<id>/collect/` | Session + CSRF (运维+) | 触发即时采集（本机 `psutil` / SSH 远端 `vmstat+free+df` / 演示采样） |
| `POST` | `/api/v1/ssh/execute/` | Session + CSRF (运维+) | Paramiko SSH 远程命令执行并自动写入审计日志 |
| `GET` | `/api/v1/dashboard/stats/` | Session | 获取总览大屏实时聚合 KPI 统计 |

---

## ⚙️ 环境变量与生产配置

复制 `.env.example` 为 `.env` 即可按需覆写配置（无需额外安装 `python-dotenv`）：

```ini
DJANGO_SECRET_KEY=replace-with-a-long-random-secret-key
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
# 可选：自定义 SSH 凭据 Fernet 加密密钥（默认由 DJANGO_SECRET_KEY 派生）
# CMDB_FERNET_KEY=
# 可选：预设全局 Agent Token
# CMDB_AGENT_TOKEN=
```

---

## 📂 项目目录结构

```text
CMDBWork/
├── agent/                  # 跨平台 Python 3 硬件与性能采集模块
│   └── collector.py
├── Api/                    # REST API、API Token 管理与 Paramiko SSH 客户端
├── CMDBWork/               # Django 5 配置、Fernet 加密工具、RBAC 装饰器、大屏与认证视图
├── Log/                    # 全链路操作审计日志模型、多维筛选与 CSV/JSON 导出
├── Service/                # 服务器资产 CRUD、多维监控指标、加密凭据与 seed_cmdb 命令
├── User/                   # 自定义 AbstractUser、三级角色权限与运维组管理
├── docs/screenshots/       # 项目界面高清演示截图
├── static/                 # 现代深色运维控制台样式与 ECharts 前端工具
├── templates/              # 全套服务端渲染模板
├── getInfo.py              # 兼容 2017 入口的跨平台采集 Agent
├── manage.py
├── requirements.txt
└── .env.example
```

---

## 🧪 运行自动化测试

项目内置 13 项覆盖资产 CRUD、Fernet 加密、跨平台 Agent、API Token 鉴权、2017 兼容上报、SSH 审计与 RBAC 权限的自动化测试：

```bash
python manage.py check
python manage.py test -v 2
```
