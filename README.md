# feishu-tech-radar-lite

> 飞书 AI 资讯机器人 · 开源精简版。定时抓取技术信息源，大模型生成结构化中文情报卡片，通过飞书长连接推送到手机。

> 国内访问镜像（Gitee）：https://gitee.com/stackharbor-dev/feishu-tech-radar-lite

## 它能做什么

- 多源抓取：官方 RSS / HackerNews / GitHub Trending / 掘金 / V2EX，适配器模式，新增信息源只需实现一个基类
- 归一化与排序：不同来源统一成标准条目，按权重、热度、时间排序去重
- 飞书卡片渲染：结构化情报卡片（标题、摘要、来源、标签、交互按钮）
- 任意 OpenAI 兼容大模型端点，不绑定厂商

## 精简版包含什么

| 模块 | 说明 |
| --- | --- |
| `techradar/ingest/` | 信息源适配器框架与 5 个现成适配器（RSS / HN / GitHub Trending / 掘金 / V2EX） |
| `techradar/feishu/cards.py` | 飞书交互卡片构建 |
| `techradar/normalize.py`、`rank.py`、`dedup.py` | 条目归一化、排序、去重核心逻辑 |
| `bot/pyproject.toml` | 完整依赖清单，可据此搭建自己的工程 |

## 精简版不包含什么（完整版权益）

本仓库用于学习与技术评估，**不含**以下工程化套件，这些在持续维护的完整版中提供：

- 35 项自动化测试（单源故障、模型限流、坏响应自动降级）
- 调度器、漏推自动补推、窗口幂等、SQLite 持久化与备份
- 飞书 WebSocket 常驻进程、手机端指令（加源/筛选/追问/深挖/收藏）
- open_id 白名单、审计日志、容器非 root 等安全基线
- 大模型端点合规护栏与 token 计量告警
- 5 步图文部署文档、飞书应用创建逐屏手册、成本测算与 FAQ

完整版（可直接部署的成品源码 + 全套文档）获取方式：**面包多店铺链接（上架后回填）**

## 技术栈

Python 3.11+ / httpx / feedparser / trafilatura / APScheduler / SQLAlchemy / lark-oapi / Docker

## 免责声明

本仓库仅用于学习交流。抓取信息源时请遵守目标网站 robots 协议与服务条款，控制请求频率；不要用于刷量、数据倒卖等违规场景。

## License

[MIT](./LICENSE)，版权所有 © 2026 拾码（stackharbor）
