# Runs the feed worker. Build it first: docker build -t busboard-feed:0.1 feed
# TODO (task no_zombies): remove any old feed, then run busboard-feed:0.1 in the background as feed, with an init
#   process as PID 1 that reaps the orphaned fetches.
