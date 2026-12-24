# labbox/fastapi-first-api:v3 (24 December 2026): Python 3.12 with FastAPI 0.168.4 and everything the course uses,
# installed at build time so chapters and checks work offline. warm/requirements.txt pins every package.
# v2 (FastAPI 0.165.0) stays for the live site until this version is deployed.
FROM labbox/python:v2
USER root
COPY warm/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --break-system-packages -r /tmp/requirements.txt && rm /tmp/requirements.txt
USER 1000
