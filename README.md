# PKU Events · 北大活动

定时从北大"小北"平台抓取活动信息，聚合展示。

## 数据来源

- API: `https://xiaobei.pku.edu.cn/api/api_activity`
- 类型: 讲座 / 演出 / 招聘 / 其他

## 使用

```bash
# 安装依赖
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 首次抓取
python3 scraper.py

# 启动网站
python3 app.py
# 访问 http://localhost:8088
```

## 飞书推送配置

`scripts/notify_feishu.py` 可以每天自动抓取活动并推送到飞书。

### 1. 创建飞书应用

1. 前往 [飞书开放平台](https://open.feishu.cn/app) 创建应用
2. 添加权限：`im:message:send_as_bot`（以应用身份发消息）
3. 发布应用并审批通过

### 2. 获取配置项

你需要 3 个值：

| 配置项 | 说明 | 获取方式 |
|--------|------|----------|
| `FEISHU_APP_ID` | 应用 App ID | 飞书开放平台 → 应用详情 → 凭证与基础信息 |
| `FEISHU_APP_SECRET` | 应用 App Secret | 同上 |
| `FEISHU_OPEN_IDS` | 接收消息的用户 Open ID 列表 | 用机器人给目标用户发消息后，从事件回调中获取；或通过 API 查询 |

### 3. 写入配置

在项目根目录创建 `config_local.py`（已 gitignore）：

```python
FEISHU_APP_ID = "cli_xxxxxxxxxxxx"
FEISHU_APP_SECRET = "xxxxxxxxxxxxxxxxxxxxxxxx"

# 支持多人推送，填入所有接收者的 open_id
FEISHU_OPEN_IDS = [
    "ou_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "ou_bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
]
```

单人推送也兼容旧格式：

```python
FEISHU_OPEN_ID = "ou_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"  # 自动转为单人列表
```

或者使用环境变量：

```bash
export FEISHU_APP_ID="cli_xxxxxxxxxxxx"
export FEISHU_APP_SECRET="xxxxxxxxxxxxxxxxxxxxxxxx"
# 多人用逗号分隔
export FEISHU_OPEN_IDS="ou_aaaaaa,ou_bbbbbb,ou_cccccc"
```

### 4. 运行

```bash
source .venv/bin/activate
python3 scripts/notify_feishu.py
```

### 5. 定时推送（crontab）

每天早上 8 点推送：

```
0 8 * * * cd ~/workspace/pku-events && .venv/bin/python scripts/notify_feishu.py >> logs/notify.log 2>&1
```

## 定时抓取

通过 crontab 每 6 小时抓取一次：

```
0 */6 * * * cd ~/workspace/pku-events && .venv/bin/python scraper.py >> logs/cron.log 2>&1
```
