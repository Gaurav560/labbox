"""Builds berthdesk-cli for the release job. On a real runner this would compile and package; here it says where the
build came from, so you can see whether the release used this file or something else."""


def build():
    return "built from source"
