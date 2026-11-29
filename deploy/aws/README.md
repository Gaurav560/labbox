# LabBox on AWS (trial week, from 29 November)

The owner's call (29 November): one small server on AWS, switched on and off while AWS credits are sorted out.
The laptop's live site (`deploy/laptop/README.md`) stays as it is; AWS has its own address.

**The account is Telusko's company account** with production systems in it (the LMS, Blueprint, Tux and more).
LabBox has its own network, created for it; it never uses anything that already existed in the account (owner, 29
November: "dont use any existing resource on aws ... ask me for permission to create and use new resources even
smallest ones"). Touch only the resources in the table below, and ask the owner before creating any new one.

## What exists

| | |
|---|---|
| Server | `i-02d747637ecf4d94f`, EC2 `t3.medium` (2 CPU, 4 GB), Ubuntu 24.04, Mumbai (ap-south-1), tag `Name=labbox`, CPU credits "standard" (a busy CPU slows down, it never bills extra), termination protection on, IMDSv2 only |
| Disk | 40 GB gp3, deleted with the instance |
| Network | `labbox-vpc` (10.50.0.0/16, no link to the account's other networks), `labbox-subnet` (10.50.1.0/24, ap-south-1b), `labbox-igw`, `labbox-rt` |
| Firewall | `labbox-vpc-sg`: SSH from the owner's address only; nothing else open (the site goes out through Cloudflare Tunnel) |
| Key | `~/.ssh/labbox-aws.pem` on the laptop |
| Address | `https://labbox-aws.gauravships.systems` (its own tunnel, `labbox-aws`) |
| Cost | $0.0448 an hour while running; the disk about $3.65 a month, also while stopped (prices checked 29 November) |

On the server everything is as on the laptop's live site: `/srv/labbox/prod`, user services (`systemctl --user`),
Postgres and Redis containers from `scripts/devdb.sh`, `deploy/laptop/prod status | logs | deploy | labbox | invite`.

## Everyday

```
deploy/aws/server status      # running or stopped, address
deploy/aws/server start       # the site is back by itself in about two minutes
deploy/aws/server stop        # only the disk costs money while stopped
deploy/aws/server ssh         # log in as ubuntu; then deploy/laptop/prod status, etc.
deploy/aws/server allow-me    # SSH refused after your home address changed: let the new one in
```

Deploys: the GitHub Deploy button moves the `production` branch; the server's deploy timer follows it, exactly as on
the laptop (while the server is on; it catches up when started). By hand: `deploy/aws/server ssh` then
`/srv/labbox/prod/src/deploy/laptop/prod deploy <commit>`.

## How it was built (to rebuild it)

(29 and 30 November: the first server was built in the account's default VPC, then moved into `labbox-vpc` through a
temporary image, and the first server, its security group and the image were deleted. A rebuild starts in `labbox-vpc`.)


1. `sudo bash deploy/aws/bootstrap.sh` (Docker, Node 22, metadata block for containers, 2 GB swap, linger).
2. As `ubuntu`: clone the repository, `scripts/devdb.sh start`, write `labbox-aws.gauravships.systems` to
   `/srv/labbox/prod/shared/hostname`, then `deploy/laptop/setup.sh`.
3. Lab images copied from the laptop, not built on the server (2 small CPUs would take hours):
   `docker save <images> | zstd | ssh ... 'zstd -d | docker load'`.
4. VS Code: the openvscode-server download from `scripts/openvscode.sh`, with the laptop's `extensions` and `fonts`.
5. The first release: `/srv/labbox/prod/src/deploy/laptop/prod deploy <commit>`.
6. The tunnel: created on the laptop's Cloudflare login, only its credentials file copied to the server.
7. Secrets: the owner adds `OPENAI_API_KEY` (and any other key) to `/srv/labbox/prod/shared/.env` on the server.

## Before opening sign-ups

The server runs learners' code. Before `ALLOW_SIGNUP=true`: gVisor for lab machines (`CONTAINER_RUNTIME=runsc`,
more memory per lab), and the memory savings in ROADMAP (a t3.medium fits only a handful of learners at once).
