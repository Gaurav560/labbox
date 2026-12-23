# Go from zero: the Go toolchain, with every standard package of the course compiled in advance.
FROM labbox/go:v2
COPY --chown=1000:1000 warm /tmp/warm
# Go empties its build cache by itself: once a day it deletes every result that nobody used for five days, and it goes by
# the date of the file. In an image older than that, the first `go run` threw the ready-made standard library away, and
# every Check compiled it again (25 to 30 seconds). Files dated 2037 are never five days old.
RUN cd /tmp/warm && go build ./... && go run ./program && go vet ./... && go test -count=1 ./... && go test -count=1 -cover ./... \
    && cd / && rm -rf /tmp/warm \
    && find /opt/gocache -type f -exec touch -d 2037-12-31 {} +
