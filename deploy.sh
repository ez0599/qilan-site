#!/bin/bash
# 把 qilan-site 部署到 VPS 并重载 nginx
set -euo pipefail
cd "$(dirname "$0")"
rsync -a --delete --exclude index.src.html --exclude deploy --exclude .git --exclude README.md --exclude deploy.sh ./ root@187.53.94.8:/var/www/qilan/
ssh -o BatchMode=yes root@187.53.94.8 'nginx -t -q && systemctl reload nginx && echo "deployed -> /var/www/qilan"'
