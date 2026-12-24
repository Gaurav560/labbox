#!/usr/bin/env bash
# platform.sh: runs Opsdesk the way a platform does: two copies of the jar, behind one door with HTTPS (Platform.java).
#   bash platform.sh                                          Ctrl+C ends everything
#   bash platform.sh --opsdesk.requests-per-minute=1000000    a setting for both copies
#   bash platform.sh own-keys                                 the mistake: each copy seals its forms with a key of its own
cd "$(dirname "$0")" || exit 1
DIR=/tmp/opsdesk-platform; mkdir -p "$DIR"
[ -f target/opsdesk-1.1.0.jar ] || { echo "There is no target/opsdesk-1.1.0.jar. Release 1.1.0 is your second task here. Then: mvn -q -o package -DskipTests"; exit 1; }
# A certificate for the name. A real platform gets one from an authority that every computer trusts. The lab signs its own.
[ -f "$DIR/door.pem" ] || {
  STORE=(-keystore "$DIR/door.p12" -storepass only-for-the-lab -alias door)
  keytool -genkeypair "${STORE[@]}" -keyalg EC -validity 30 -dname CN=opsdesk.kaveri.cloud -ext san=dns:opsdesk.kaveri.cloud 2> /dev/null
  keytool -exportcert "${STORE[@]}" -rfc > "$DIR/door.pem" 2> /dev/null
}
# One platform at a time: a new one ends the one before it, and waits until its two copies are gone.
pkill -f 'java Platform[.]java' && echo "The platform that still ran ends now."
for _ in {1..100}; do pgrep -f 'profiles[.]active=platform' > /dev/null || break; sleep 0.3; done
exec java Platform.java "$@"
