# The same Python, FastAPI, uvicorn, redis client and redis-cli as the Redis lab, plus k6 so learners can run
# their own load tests (chapters 1 to 10). k6 (Grafana, AGPL-3.0) is copied in as a separate tool.
FROM labbox/redis-in-practice:v1
USER root
COPY --from=grafana/k6:0.55.0 /usr/bin/k6 /usr/local/bin/k6
USER 1000
