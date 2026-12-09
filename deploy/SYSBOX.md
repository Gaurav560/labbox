# Sysbox: Docker and Kubernetes inside lab machines (Phase F)

Sysbox (free, open source, Docker Inc.) is a container runtime, `sysbox-runc`, that lets a lab machine run its own
Docker and Kubernetes without `--privileged`: the machine's root is mapped to an unprivileged user on the host (user
namespaces) and it sees only its own processes.

## Tested (9 December 2026, this laptop: Ubuntu 26.04, kernel 7.0.0-43, containerd 2.4.2, Docker 29.10)

Sysbox CE 0.7.2 (released 23 November 2026):
- `docker:dind` under `--runtime=sysbox-runc`, not privileged: the inner Docker 29.10.1 (overlayfs) runs `hello-world`;
  root inside is host uid 165536; the machine sees 6 processes, only its own.
- `rancher/k3s:latest` under sysbox-runc: the node is Ready in 21 seconds (spec target: 90), a pod runs nginx and
  serves its page. About 310 MB for k3s, 26 MB for an idle inner Docker.

## In LabBox

`runtime: sysbox` in a lab.yaml, with `image:` built on `labbox/docker:v1` (images/docker). The machine starts as root
(Sysbox root: host uid 165536 and up) so `labbox-machine` can start dockerd; every terminal, VS Code and exec runs as
the learner, who is in the docker group. `workspace.network: lab` with `packages: [docker]` lets `docker pull` reach
Docker Hub through the machine's proxy and nothing else. A check container for such a lab also runs under Sysbox as
root; a check that needs Docker starts it with `labbox-machine <command>`. The inner Docker's layers live in
/var/lib/sysbox on the host (not counted in the learner's 2 GB folder quota yet).

Kubernetes: `image:` built on `labbox/kube:v1` (images/kube): k3s on the machine's own Docker, so `docker build`
images run in pods without a registry. kubectl and helm for the learner; KUBECONFIG=/etc/rancher/k3s/k3s.yaml.
Node Ready in 8 to 20 seconds; give the lab `resources.memory: 2g`.

Docker Hub limits anonymous pulls per IP address, and all machines on the server share one, so the backend runs one
pull-through cache, `labbox-docker-mirror` (`registry:3`, volume of the same name), and joins it to every Sysbox lab
network as `mirror`. Each inner Docker lists `http://mirror:5000` as its registry mirror. `DOCKERHUB_USERNAME` and
`DOCKERHUB_TOKEN` (optional, backend environment) give it a Docker Hub account.

## Installing on a machine

The installer restarts Docker and refuses while any container exists (running or stopped). Data in named volumes
(Postgres, Redis) and the learners' folders survive; containers do not.

```
wget https://github.com/nestybox/sysbox/releases/download/v0.7.2/sysbox-ce_0.7.2.linux_amd64.deb
docker rm -f $(docker ps -aq)              # containers only; volumes stay
sudo apt-get install -y ./sysbox-ce_0.7.2.linux_amd64.deb
docker info --format '{{range $k,$v := .Runtimes}}{{$k}} {{end}}'   # lists sysbox-runc
```

Ubuntu 24.10 and later (this laptop, 26.04) ship an AppArmor profile for `fusermount3` that blocks sysbox-fs
(`apparmor="DENIED" ... profile="fusermount3" name="/var/lib/sysboxfs/..."`). The fix allows FUSE mounts only under
/var/lib/sysboxfs, through the profile's local include:

```
sudo cp deploy/sysbox-apparmor-fusermount3 /etc/apparmor.d/local/fusermount3
sudo apparmor_parser -r /etc/apparmor.d/fusermount3
```

## The AWS server (installed 9 December, 01:57 IST: about 30 seconds of downtime)

Done with a fresh database backup first (`backups/labbox-pre-sysbox-20261209-015731.dump`), the deb checked against the
release's sha256, then Postgres and Redis recreated by `scripts/devdb.sh` (9 accounts, data intact). The learners'
stopped machines were removed (their workspace folders stay; machines are rebuilt on the next visit).

What it was before:

Ubuntu 24.04.5, kernel 7.0.0-1018-aws, containerd 2.4.2, Docker 29.10.1: the same kernel and containerd as the tested
laptop, and no fusermount3 AppArmor profile (no fix needed). The install means a few minutes of downtime: stop the
backend and worker (`deploy/laptop/prod` commands), remove the containers (Postgres and Redis keep their volumes;
`scripts/devdb.sh` recreates them), install, start everything, check `/api/health`. Memory: 8 GB, about 6.7 GB free;
a Kubernetes lab machine needs about 1 GB with its workloads.
