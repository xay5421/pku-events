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

## 定时抓取

通过 crontab 每 6 小时抓取一次：

```
0 */6 * * * cd ~/workspace/pku-event && .venv/bin/python scraper.py >> logs/cron.log 2>&1
```
