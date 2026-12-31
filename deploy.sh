#!/bin/bash
# 把 qilan-site 部署到 VPS：静态站 → /var/www/qilan，茶摊服务 → /opt/qilan-gate，然后重载
set -euo pipefail
cd "$(dirname "$0")"
H=root@187.53.94.8

# 1) 静态站（gate/ 不进 web root）
rsync -a --delete --exclude index.src.html --exclude deploy --exclude .git --exclude README.md \
  --exclude deploy.sh --exclude gate ./ "$H:/var/www/qilan/"

# 2) 茶摊服务 + systemd + nginx
ssh -o BatchMode=yes "$H" 'mkdir -p /opt/qilan-gate /var/lib/qilan-gate /etc/qilan-gate'
rsync -a gate/gate.py gate/content.json gate/style.css "$H:/opt/qilan-gate/"
rsync -a --delete --exclude '__pycache__' gate/qilangate/ "$H:/opt/qilan-gate/qilangate/"
rsync -a gate/stall_patrol.py "$H:/usr/local/bin/qilan_stall_patrol.py"
rsync -a deploy/qilan-gate.service "$H:/etc/systemd/system/qilan-gate.service"
rsync -a deploy/nginx-qilan.me.conf "$H:/etc/nginx/sites-available/qilan.me.conf"

ssh -o BatchMode=yes "$H" 'set -e
  id qilangate >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin qilangate
  if [ ! -f /etc/qilan-gate/admin.key ]; then
    head -c 24 /dev/urandom | od -An -tx1 | tr -d " \n" > /etc/qilan-gate/admin.key
    chown root:qilangate /etc/qilan-gate/admin.key
    chmod 640 /etc/qilan-gate/admin.key
  fi
  chown root:qilangate /etc/qilan-gate /etc/qilan-gate/admin.key
  chmod 750 /etc/qilan-gate
  mkdir -p /var/lib/qilan-gate && chown -R qilangate:qilangate /var/lib/qilan-gate
  chmod 644 /opt/qilan-gate/gate.py /opt/qilan-gate/content.json /opt/qilan-gate/style.css
  chmod -R a+rX /opt/qilan-gate/qilangate
  chmod 755 /usr/local/bin/qilan_stall_patrol.py
  systemctl daemon-reload
  systemctl enable qilan-gate >/dev/null 2>&1 || true
  systemctl restart qilan-gate
  sleep 1
  systemctl is-active --quiet qilan-gate
  nginx -t -q && systemctl reload nginx
  echo "deployed -> /var/www/qilan + qilan-gate (active)"'
