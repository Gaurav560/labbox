# The box for Busboard's feed worker, with limits. Write the command here, then run: bash run.sh
docker rm -f boxed 2>/dev/null
docker run -d --name boxed --hostname depot-7 --memory 64m --cpus 0.5 --pids-limit 50 busybox:1.37 sleep 3600
