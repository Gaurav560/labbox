# A terminal opened while the machine is still starting Docker (and Kubernetes) waits for it, so the first command works.
if [ ! -e /run/labbox-ready ]; then
  printf 'Starting this machine\047s Docker%s...' "$([ "${LABBOX_KUBE:-}" = 1 ] && echo ' and Kubernetes')"
  i=0
  while [ ! -e /run/labbox-ready ] && [ "$i" -lt 120 ]; do sleep 0.5; i=$((i + 1)); done
  echo ' ready.'
fi
