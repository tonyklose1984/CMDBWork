# CMDBWork v2.0 — 现代化运维资产与监控管理平台

> **From 2017 to 2026**：本项目始于 2017 年春节（`v1.0-2017`）学习 Python 2.7 + Django 1.8 时的 CMDB 练手项目，现已全面重构升级为基于 **Python 3.11+ & Django 5.2** 的现代化运维管理平台。
> 2017 年原始归档代码已完整保留在 Git Tag [`v1.0-2017`](https://github.com/tonyklose1984/CMDBWork/releases/tag/v1.0-2017) 中。

---

## ✨ v1.0 (2017) → v2.0 升级亮点对照

| 维度 | v1.0 (2017 怀旧原版) | v2.0 (现代重构版) |
| --- | --- | --- |
| **运行栈** | Python 2.7 + Django 1.8.16 | **Python 3.11+ + Django 5.2 LTS** |
| **身份与安全** | 自写 MD5（16位字段）、注释掉 CSRF、SSH 密码明文入库 | **Django `AbstractUser` + PBKDF2 哈希 + CSRF 全开启 + Fernet 加密 SSH 凭据 + Bearer API Token** |
| **权限体系** | 仅展示用户列表（含密码列） | **完整 RBAC 三级角色（超级管理员 / 运维工程师 / 只读访客）+ 运维组管理** |
| **采集 Agent** | 仅限 CentOS 7 + 写死网卡名 `eno16777736` (`urllib2`) | **跨平台 Python 3 Agent (`getInfo.py`)**，原生支持 Windows / Linux / macOS、智能 Upsert、单次与守护周期上报 |
| **资产管理** | 仅列表查看，「添加服务器」弹窗占位 | **完整增删改查、多维筛选搜索、标签、本机一键采集、CSV 导出** |
| **性能监控** | 写死 `serverId=1` 且 X 轴误绑定 CPU 值 | **ECharts 5 多维趋势图（CPU / 内存 / 磁盘）+ 集群总览大屏 + 环境分布环图 + 即时采样** |
| **远程终端** | 简单表单提交命令 | **现代 Web Remote Shell**（托管加密凭据直连 + 临时连接 + 快捷巡检指令 + stdout/stderr 分色 + 耗时与退出码） |
| **审计日志** | 未实现 | **全链路操作审计闭环**（登录、资产变更、SSH 命令输出、Agent 心跳、权限变更）+ 筛选/展开详情/CSV & JSON 导出 |
| **工程规范** | 仓库含 `.idea` / `.pyc` / `db.sqlite3` | 清理历史构建垃圾，完善 `.gitignore`、`requirements.txt`、`.env.example` 与自动化测试 |

---

## 🚀 快速启动（本地体验）

### 1. 准备虚拟环境并安装依赖

```bash
git clone https://github.com/tonyklose1984/CMDBWork.git
cd CMDBWork

# 创建并激活虚拟环境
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

`seed_cmdb` 命令是幂等的，会自动完成以下初始化：
- 创建三个不同角色的体验账号：
  - **超级管理员**：`admin` / `Admin@123456`
  - **运维工程师**：`tony_ops` / `Ops@123456`
  - **只读访客**：`guest` / `Guest@123456`
- 采集**当前运行本机的真实硬件与实时负载**作为本机工作站节点；
- 初始化 5 台模拟企业集群主机（生产/预发/开发）及 20 组历史监控曲线与默认 API Token。

### 3. 启动运维控制台

```bash
python manage.py runserver 8000
```

浏览器访问 `http://127.0.0.1:8000/` 即可登录体验（登录页支持一键填充演示账号）。

---

## 🛰️ 跨平台采集 Agent (`getInfo.py`)

保留了 2017 年经典的 `getInfo.py` 入口文件名，底层已升级为支持 **Windows / Linux / macOS** 的 Python 3 采集器：

```bash
# 1. 仅在本地试运行，打印采集到的硬件与实时性能 JSON
python getInfo.py --dry-run

# 2. 单次采集并上报到 CMDBWork（Token 可在 Web「API 与 Agent 中心」一键复制）
python getInfo.py --server http://127.0.0.1:8000 --token <YOUR_API_TOKEN>

# 3. 守护进程模式：每 30 秒持续心跳上报生产节点
python getInfo.py --server http://127.0.0.1:8000 --token <YOUR_API_TOKEN> --env prod --region 华东机房 --interval 30
```

---

## 🔌 主要 REST API 端点

| 方法 | 路径 | 鉴权方式 | 说明 |
| --- | --- | --- | --- |
| `POST` | `/api/v1/agent/report` | Bearer Token / Session | Agent 资产与监控指标上报（支持 Upsert 与 2017 表单兼容） |
| `GET` | `/api/v1/servers/` | Bearer Token / Session | 获取全部纳管服务器资产及最新监控指标 |
| `GET` | `/api/v1/servers/<id>/metrics/` | Session | 获取单机时序监控数据（供 ECharts 渲染） |
| `POST` | `/api/v1/servers/<id>/collect/` | Session + CSRF (运维+) | 触发即时采集（本机 psutil / SSH 远端 / 演示模拟） |
| `POST` | `/api/v1/ssh/execute/` | Session + CSRF (运维+) | Paramiko SSH 远程命令执行并自动记录审计日志 |
| `GET` | `/api/v1/dashboard/stats/` | Session | 获取集群实时汇总统计 |

---

## 📂 项目目录结构

```text
CMDBWork/
├── agent/                  # 跨平台 Python 3 硬件与性能采集模块
│   └── collector.py
├── Api/                    # REST API、API Token 管理与 Paramiko SSH 客户端
├── CMDBWork/               # Django 核心配置、Fernet 加密工具、RBAC 装饰器、总览与认证视图
├── Log/                    # 全链路操作审计日志模型、筛选与导出
├── Service/                # 服务器资产 CRUD、多维监控指标、加密 SSH 凭据与 seed_cmdb 命令
├── User/                   # 自定义 AbstractUser、角色权限与运维组管理
├── static/                 # 现代深色运维控制台样式与 ECharts 工具脚本
├── templates/              # 全套服务端渲染模板
├── getInfo.py              # 兼容 2017 的采集 Agent 入口脚本
├── manage.py
├── requirements.txt
└── .env.example
```

---

## 🧪 运行自动化测试

```bash
python manage.py test -v 2
```
