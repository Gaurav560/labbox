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
| Server | `i-02d747637ecf4d94f`, EC2 `t3a.large` (2 CPU AMD, 8 GB; was t3.medium until 30 November), Ubuntu 24.04, Mumbai (ap-south-1), tag `Name=labbox`, CPU credits "standard" (a busy CPU slows down, it never bills extra), termination protection on, IMDSv2 only |
| Disk | 40 GB gp3, deleted with the instance |
| Network | `labbox-vpc` (10.50.0.0/16, no link to the account's other networks), `labbox-subnet` (10.50.1.0/24, ap-south-1b), `labbox-igw`, `labbox-rt` |
| Firewall | `labbox-vpc-sg`: SSH from the owner's address only; 80 and 443 open to everyone (the site) |
| Fixed address | Elastic IP `labbox-eip`, 13.204.22.68 (about $3.65 a month, on or off) |
| Key | `~/.ssh/labbox-aws.pem` on the laptop |
| Address | `https://labs.telusko.com` (since 30 November): an A record `labs` at GoDaddy (telusko.com's DNS) to the fixed address; Caddy does HTTPS (Let's Encrypt, renewed by itself). The first address, `labbox-aws.gauravships.systems` (a Cloudflare "DNS only" record), redirects to it |
| Sign-in | Telusko's own apps (30 November): Google client "LabBox" in Telusko's Google Cloud project `telusko-lms` (next to Telusko-LMS; the consent screen, External and In production, is shared, so never change it), and the GitHub OAuth app "LabBox by Telusko" in Telusko's GitHub account. Their keys are only in the server's `.env` |
| Cost | about $43 a month on all the time (server $35.99, address $3.65, disk $3.65); stopped, about $7.30 (address and disk). Prices checked 29 and 30 November |

**Why no Cloudflare proxy or tunnel (30 November):** on the free plan Cloudflare served Indian visitors from Marseille,
about 700 ms a request; straight to the server it is about 70 ms. The tunnel `labbox-aws` still exists in Cloudflare
but is off on the server (`~/.cloudflared/labbox.yml.unused`). Caddy runs from `deploy/aws/Caddyfile`, installed as
`/srv/labbox/prod/shared/Caddyfile` (it also sends the security headers: HSTS, nosniff, frame-ancestors; and imports
`Caddyfile.ide`, the VS Code and Preview address, once its DNS record exists) with the drop-in `~/.config/systemd/user/labbox-prod-caddy.service.d/aws.conf`, and
may bind ports 80 and 443 through `setcap cap_net_bind_service` on `~/.local/bin/caddy` (redo it if setup.sh replaces
Caddy).

**VS Code and Preview websockets (10 December, `DECISIONS.md`):** Caddy carries them itself. The Caddyfile imports
`/srv/labbox/prod/current/deploy/aws/machine_ws*.caddy` from the current release (a pattern: a rollback to a release
without the file imports nothing, and the backend's own relay carries the websockets); before each websocket to /ide or /preview, Caddy asks the backend (`/api/proxy/auth`) which machine it may
reach. Installing a changed Caddyfile (once, by hand, as before): copy it to `/srv/labbox/prod/shared/Caddyfile`, check
it with `~/.local/bin/caddy validate --config /srv/labbox/prod/shared/Caddyfile --adapter caddyfile`, then
`systemctl --user restart labbox-prod-caddy`. Without the import line the backend's own relay carries them, as before.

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

## New lab images

Every image carries a fingerprint of its sources (the label `labbox.source`, `scripts/image_source.sh`), and a changed
image gets a new tag (`images/tags`, `lab.yaml`). A release builds only the images the server does not have; the live
site keeps its own until the switch. When a base image changed, that is every lab: an hour or more on a small server.
Two ways to make it short, both before the deploy:

- Build them on the server while it is large (four CPUs or more):
  `git -C /srv/labbox/prod/src fetch && git -C /srv/labbox/prod/src worktree add --detach /tmp/next <commit>`, then
  `/tmp/next/scripts/build_lab_images.sh --missing`. `--list` prints what is left to build.
- Or copy them from the laptop, where `scripts/build_lab_images.sh` built them with the same fingerprints:
  `docker save <images> | zstd | deploy/aws/server ssh 'zstd -d | docker load'`.

**Disk.** All 41 images take about 14 GB, and the old release keeps its own 14 GB beside them until it is no longer needed
for a rollback. The server's 40 GB disk does not hold both: `release.sh` looks first and stops with "NOT ENOUGH DISK"
(nothing has changed then). Before a release that changes a base image, make the disk 80 GB (about $4 a month more; the
owner decides). Later, when the release has proved itself, remove the images that neither the live nor the previous
release names: `docker images 'labbox/*'` lists them, `docker rmi <image>` removes one, and Docker refuses while a
learner's machine still uses it (it is rebuilt from the new image the next time the learner opens the lab). Keep every image
that a custom lab names: learners' own labs stay on the base image they were made with, and no release builds that one again
(`grep -h ^image /srv/labbox/custom-labs/*/lab.yaml | sort -u`). So never run `docker image prune -a` or `docker system prune -a` here.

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
6. The address: an Elastic IP on the server, ports 80 and 443 in `labbox-vpc-sg`, an A record "DNS only" in
   Cloudflare, `deploy/aws/Caddyfile` installed as described above.
7. Secrets: the owner adds `OPENAI_API_KEY` (and any other key) to `/srv/labbox/prod/shared/.env` on the server.

## Sign-up is open (owner, 30 November)

`ALLOW_SIGNUP=true` on the AWS site for the trial week ("keep it open"). The server runs strangers' code: it sits in
its own VPC, containers cannot reach the metadata service, and the OpenAI budgets stay on. Before announcing it widely:
gVisor for lab machines (`CONTAINER_RUNTIME=runsc`, more memory per lab) and the memory savings in ROADMAP (a t3.medium
fits only a handful of learners at once).

## Learners' disk and backups in S3 (9 December, owner: "go AWS")

New AWS resources, all tagged `project=labbox` (about $4.60 a month together):

| Resource | What | Cost |
|---|---|---|
| EBS volume `vol-03ce647efbb147456` (Name `labbox-volumes`) | gp3, 50 GiB, encrypted, ap-south-1b, attached to `labbox` as /dev/sdf | $4.56 a month |
| S3 bucket `labbox-backups-e7ec0133` | private (public access blocked), AES256, HTTPS only, objects deleted after 30 days | under 1 cent a month |
| IAM role and instance profile `labbox-backup` | attached to `labbox`; may only add files to that bucket (PutObject, ListBucket) | free |

On the server:
- The volume is XFS (label `labboxvols`) mounted with `prjquota` at `/srv/labbox/prod/volumes` (fstab, `nofail`). The old
  folder is kept as `/srv/labbox/prod/volumes.old-20261209` (ask the owner before deleting it).
- `labbox-volume-quota.timer` (root, every minute) runs `/usr/local/sbin/labbox-volume-quota` (`deploy/aws/volume_quota.sh`):
  every learner folder `u<id>` becomes XFS project `<id>` with a 2 GB hard limit (the app's own 500 MB message answers
  first). Report: `sudo xfs_quota -x -c "report -p -h" /srv/labbox/prod/volumes`.
- `labbox-backup-s3.timer` (user ubuntu, 21:30 UTC, after the 21:00 backup) runs `/usr/local/bin/labbox-backup-s3`
  (`deploy/aws/backup_to_s3.sh`) with the AWS CLI snap: `aws s3 sync` of the `.dump` files, never deleting in S3.
  List: `aws s3 ls s3://labbox-backups-e7ec0133/db/ --region ap-south-1`. Restore: `aws s3 cp` the dump down (from the
  laptop's AWS login; the server's role cannot read), then `pg_restore` as in the backup notes.
