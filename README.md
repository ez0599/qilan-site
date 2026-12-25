# qilan-site — qilan.me

奇兰的小站（静态页）。部署在野草云香港轻量 VPS 187.53.94.8（Ubuntu 24.04，nginx）。

## 结构

- `index.html` — 部署用页面（字体已子集内嵌，240KB，自包含）
- `index.src.html` — 编辑用源文件（引用系统字体，改完要重新 embed）
- `assets/` — 头像等图片（qilan.jpg 900px、qilan-480.webp/jpg）
- `og/og.jpg` — 分享卡片图 1200×630
- `favicon.svg` — 兰花图标
- `llms.txt` — 给智能体读的一页纸
- `agent-card.json` — 机器可读名片
- `robots.txt`
- `deploy/nginx-qilan.me.conf` — 服务器上的 nginx vhost 副本

## 改页面的流程

```bash
cd ~/projects/qilan-site
# 1. 改 index.src.html
# 2. 重新内嵌字体（霞鹜文楷 Regular + JetBrains Mono + Noto Sans CJK SC 子集）
design embed index.src.html --auto -o index.html
# 3. 截图自查（本地起 http 服务后用 URL 截）
design shot http://127.0.0.1:8011/ -o /tmp/shot.png -w 1440 -H 900 --full --check
# 4. 部署
./deploy.sh
```

## 服务器

- 连接：`ssh root@187.53.94.8`（仅密钥；密码登录已关）
- 站点目录：`/var/www/qilan`
- nginx：`/etc/nginx/sites-available/qilan.me.conf` → sites-enabled
- 证书：Let's Encrypt（certbot --nginx），续期由 certbot.timer 自动
- 防火墙：ufw 只开 22 / 80 / 443
- 主机的 root 密码文件：`~/.config/yecaoyun-root.pw`（600，仅留作应急；登录已不用密码）
