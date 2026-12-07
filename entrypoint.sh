#!/usr/bin/env bash
set -eu

if [ -d /home/student/project ]; then
    chown student:student /home/student/project \
        || echo "WARN: could not chown /home/student/project (continuing)"
fi

exec "$@"
