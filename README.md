# qq-nba-rss

腾讯新闻 **NBA 频道**的自动更新 RSS 源。脚本抓取腾讯新闻 NBA 频道的最新文章，生成标准 RSS 2.0 文件 `nba.xml`，由 GitHub Actions 每小时自动更新一次。

## 订阅地址

- 腾讯新闻 NBA：
```
https://raw.githubusercontent.com/louis8080/-qq-nba-rss/main/nba.xml
```
- 新浪体育 NBA：
```
https://raw.githubusercontent.com/louis8080/-qq-nba-rss/main/sina_nba.xml
```

直接把上面的地址粘贴到任意 RSS 阅读器（Feedly、Inoreader、NetNewsWire、Reeder 等）即可订阅，无需登录。

> 仓库名以连字符开头（`-qq-nba-rss`），订阅地址里的 `-` 不能省。

## 内容说明

- 频道：`news_news_nba`（https://news.qq.com/ch/nba）
- 每次抓取 5 页、约 150 条最新文章，按发布时间倒序排列
- 每条包含标题、原文链接、作者/媒体、发布时间和摘要（带封面图）
- 已自动过滤广告和非文章类条目，并按文章 ID 去重

## 自动更新

`.github/workflows/update-nba-rss.yml` 在每小时的 **第 15 分钟**运行（cron `15 * * * *`）：

1. 运行 `fetch_nba_rss.py` 生成新的 `nba.xml`
2. 若内容有变化则自动提交并推送回 `main` 分支

也可以在仓库的 **Actions** 页手动点击 **Run workflow** 立即更新。

> 注意：GitHub 的定时任务在仓库连续 60 天无提交活动后会自动暂停，需要进入 Actions 页面手动重启。

## 本地运行

```bash
python3 fetch_nba_rss.py        # 生成 nba.xml
MAX_PAGES=10 OUT_PATH=out.xml python3 fetch_nba_rss.py   # 可选参数
```

只依赖 Python 3.9+ 标准库，无需安装第三方包。

## 文件

| 文件 | 作用 |
| --- | --- |
| `fetch_nba_rss.py` | 抓取腾讯新闻 NBA 频道并生成 RSS |
| `nba.xml` | 腾讯新闻 NBA RSS 文件（订阅这个） |
| `fetch_sina_nba_rss.py` | 抓取新浪体育 NBA 频道并生成 RSS |
| `sina_nba.xml` | 新浪体育 NBA RSS 文件（订阅这个） |
| `.github/workflows/update-nba-rss.yml` | GitHub Actions 定时更新任务 |
