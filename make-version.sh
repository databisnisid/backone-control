#!/bin/sh
# Emit APP_VERSION and GIT_COMMIT for Docker build args.
# Usage: eval "$(./make-version.sh)" ; docker compose build
v=$(git describe --tags --always --dirty 2>/dev/null || echo dev)
c=$(git rev-parse --short HEAD 2>/dev/null || echo unknown)
echo "APP_VERSION=${v}"
echo "GIT_COMMIT=${c}"
