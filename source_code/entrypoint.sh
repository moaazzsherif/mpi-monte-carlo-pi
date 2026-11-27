#!/usr/bin/env bash
set -eu

for dir in /home/student/work /home/student/results; do
    if [ -d "$dir" ]; then
        chown -R student:student "$dir" \
            || echo "WARN: could not chown $dir (continuing)"
    fi
done

exec "$@"
