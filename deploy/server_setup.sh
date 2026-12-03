#!/usr/bin/env bash
# One-time setup of the Oracle Cloud server (Ubuntu 24.04, Arm). Safe to run again.
#   curl -fsSL https://raw.githubusercontent.com/4umr/psx-news-pipeline/main/deploy/server_setup.sh | bash
set -e
sudo apt-get update -q
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -q python3-venv python3-dev git gh build-essential \
  libxml2-dev libxslt1-dev fonts-dejavu-core curl
if ! swapon --show | grep -q /swapfile; then  # 2 GB of swap as a safety margin for chart rendering
  sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile >/dev/null && sudo swapon /swapfile
  grep -q /swapfile /etc/fstab || echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi
sudo timedatectl set-timezone Asia/Karachi
[ -d /opt/psx-pipeline/.git ] || sudo git clone -q https://github.com/4umr/psx-news-pipeline.git /opt/psx-pipeline
sudo chown -R "$USER:$USER" /opt/psx-pipeline
cd /opt/psx-pipeline
git pull -q --ff-only || true
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt
[ -f /etc/psx-pipeline.env ] || sudo install -m 600 -o "$USER" -g "$USER" deploy/psx-pipeline.env.example /etc/psx-pipeline.env
sed "s/^User=.*/User=$USER/" deploy/psx-pipeline.service | sudo tee /etc/systemd/system/psx-pipeline.service >/dev/null
sudo systemctl daemon-reload
.venv/bin/python -m compileall -q pipeline && echo "SETUP OK. Next: fill in /etc/psx-pipeline.env, then: sudo systemctl enable --now psx-pipeline"
