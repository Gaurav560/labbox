# Busboard API, image busboard-api:0.5. One stage, on the full Python image, test tools and all.
# TODO (task small_image): split it: a builder stage FROM python:3.15 that installs requirements.txt into a virtual
#   environment at /opt/venv, and a final stage FROM python:3.15-slim that copies only /opt/venv and the code.
# TODO (task test_stage): add a stage named test, built on the builder, that installs requirements-dev.txt, copies the
#   code and runs pytest; docker build --target test . must pass.
FROM python:3.15
WORKDIR /app
COPY requirements.txt requirements-dev.txt ./
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt -r requirements-dev.txt
COPY . .
ENV BOARD_CITY=Varunpur BOARD_REFRESH_S=5
ARG VERSION=dev
LABEL org.opencontainers.image.version=$VERSION
ENV BUSBOARD_VERSION=$VERSION
EXPOSE 8080
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
