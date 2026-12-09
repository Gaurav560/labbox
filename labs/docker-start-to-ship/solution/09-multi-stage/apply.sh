docker build -q --target test . >/dev/null
docker build -q --build-arg VERSION=0.5.0 -t busboard-api:0.5 . >/dev/null
