# The package proxy (item 5, 5 December): a lab machine on its private network reaches its language's package
# registry through this, and nothing else. One per machine, started by backend/app/services.py (_ensure_egress).
FROM alpine:3.21
RUN apk add --no-cache tinyproxy && rm -f /etc/tinyproxy/tinyproxy.conf
COPY entrypoint.sh /entrypoint.sh
USER 65534:65534
EXPOSE 8888
ENTRYPOINT ["/bin/sh", "/entrypoint.sh"]
