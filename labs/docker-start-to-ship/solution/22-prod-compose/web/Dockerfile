# Busboard's web front, image busboard-web: nginx (unprivileged) with the board page and its config inside.
# Only COPY steps on top of the base: nothing runs, so it builds for any CPU without an emulator.
FROM nginxinc/nginx-unprivileged:1.30-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY html/ /usr/share/nginx/html/
