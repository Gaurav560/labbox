#!/usr/bin/env bash
# One-time host setup of the AWS server (deploy/aws/README.md), run as root on Ubuntu 24.04. Safe to run again.
# After it, the live site is set up exactly as on the laptop: deploy/laptop/setup.sh as the ubuntu user.
#
#   sudo bash deploy/aws/bootstrap.sh
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "Run with sudo" >&2; exit 1; }

APP_USER="${APP_USER:-ubuntu}"
export DEBIAN_FRONTEND=noninteractive
say() { printf '==> %s\n' "$*"; }

say "Packages"
apt-get update -q
apt-get install -y -q ca-certificates curl gnupg git zstd python3.12 python3.12-venv python3-pip iptables-persistent >/dev/null

say "Docker Engine (official repo)"
install -m 0755 -d /etc/apt/keyrings
[ -f /etc/apt/keyrings/docker.asc ] || curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  > /etc/apt/sources.list.d/docker.list
apt-get update -q
apt-get install -y -q docker-ce docker-ce-cli containerd.io docker-buildx-plugin >/dev/null
systemctl enable --now docker
usermod -aG docker "$APP_USER"

say "Node 22"
if ! command -v node >/dev/null || ! node --version | grep -q '^v22\.'; then
  curl -fsSL https://deb.nodesource.com/setup_22.x | bash - >/dev/null
  apt-get install -y -q nodejs >/dev/null
fi

say "Block containers from the EC2 metadata service"
# The instance also requires IMDSv2 tokens with a hop limit of 1, which containers cannot reach; this is the
# second wall.
iptables -C DOCKER-USER -d 169.254.169.254 -j DROP 2>/dev/null || iptables -I DOCKER-USER -d 169.254.169.254 -j DROP
netfilter-persistent save >/dev/null

say "Swap (2 GB): a short memory peak slows down instead of killing a process"
if ! swapon --show | grep -q /swapfile; then
  [ -f /swapfile ] || { fallocate -l 2G /swapfile; chmod 600 /swapfile; mkswap /swapfile >/dev/null; }
  swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
sysctl -q vm.swappiness=10
echo 'vm.swappiness=10' > /etc/sysctl.d/90-labbox.conf

say "Folders and user services"
mkdir -p /srv/labbox
chown "$APP_USER:$APP_USER" /srv/labbox
loginctl enable-linger "$APP_USER"
say "Done. Next, as $APP_USER (log in again for the docker group): see deploy/aws/README.md"
