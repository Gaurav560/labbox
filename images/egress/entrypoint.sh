#!/bin/sh
# LB_ALLOW: the registries this machine may reach, e.g. "pypi npm" (docker: Docker Hub, for Sysbox machines). Every other address is refused.
set -eu
: > /tmp/filter
for r in ${LB_ALLOW:-}; do
  case "$r" in
    pypi) printf '%s\n' '^pypi\.org$' '^files\.pythonhosted\.org$' >> /tmp/filter ;;
    npm)  printf '%s\n' '^registry\.npmjs\.org$' >> /tmp/filter ;;
    go)   printf '%s\n' '^proxy\.golang\.org$' '^sum\.golang\.org$' >> /tmp/filter ;;
    docker) printf '%s\n' '^registry-1\.docker\.io$' '^auth\.docker\.io$' '^production\.cloudflare\.docker\.com$' '^production\.cloudfront\.docker\.com$' '^docker-images-prod\.[0-9a-f]*\.r2\.cloudflarestorage\.com$' >> /tmp/filter ;;
    *) echo "unknown registry: $r" >&2; exit 1 ;;
  esac
done
cat > /tmp/tinyproxy.conf <<CONF
Port 8888
Listen 0.0.0.0
Timeout 120
MaxClients 32
LogLevel Notice
FilterDefaultDeny Yes
FilterType ere
FilterURLs Off
FilterCaseSensitive Off
Filter "/tmp/filter"
ConnectPort 443
DisableViaHeader Yes
CONF
exec tinyproxy -d -c /tmp/tinyproxy.conf
