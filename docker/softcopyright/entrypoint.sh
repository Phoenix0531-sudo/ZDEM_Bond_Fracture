#!/usr/bin/env bash
set -euo pipefail

SOURCE_SKILL="/skills/software-copyright-materials-src"
RUNTIME_SKILL="/opt/software-copyright-materials"

if [ -d "$SOURCE_SKILL" ]; then
    rm -rf "$RUNTIME_SKILL"
    mkdir -p "$(dirname "$RUNTIME_SKILL")"
    cp -a "$SOURCE_SKILL" "$RUNTIME_SKILL"
fi

export SOFTWARE_COPYRIGHT_SKILL="$RUNTIME_SKILL"

exec "$@"
