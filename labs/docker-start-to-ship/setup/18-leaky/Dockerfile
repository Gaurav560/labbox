# The feed worker image an old CI job built: it "removed" the token after using it.
FROM busybox:1.37
WORKDIR /feed
COPY feed_token.txt /feed/feed_token.txt
RUN wc -c /feed/feed_token.txt > /feed/route-map.json
RUN rm /feed/feed_token.txt
CMD ["cat", "/feed/route-map.json"]
