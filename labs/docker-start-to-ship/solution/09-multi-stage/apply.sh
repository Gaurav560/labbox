docker build -q --target test .
docker build -q --build-arg VERSION=0.5.0 -t busboard-api:0.5 .
