#!/usr/bin/env bash
# Rebuild assets/drone/x500.glb (PX4 Gazebo models plus sensors.py) and avionics.glb (avionics.py).
# Usage: tools/drone/build.sh [path to PX4-Autopilot]
# Needs: pip install numpy pillow trimesh pycollada fast-simplification shapely mapbox_earcut; Node.js (npx)
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
px4="${1:-$HOME/PX4-Autopilot}"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
gt() { npx --yes @gltf-transform/cli@4 "$@"; }

"${PYTHON:-python3}" "$here/convert.py" "$px4/Tools/simulation/gz/models/x500_base" "$tmp/raw.glb"
gt resize "$tmp/raw.glb" "$tmp/a.glb" --width 512 --height 512
gt webp "$tmp/a.glb" "$tmp/b.glb"
gt weld "$tmp/b.glb" "$tmp/c.glb"
gt meshopt "$tmp/c.glb" "$here/../../assets/drone/x500.glb" --level medium

"${PYTHON:-python3}" "$here/avionics.py" "$tmp/avionics.glb"
gt weld "$tmp/avionics.glb" "$tmp/d.glb"
gt meshopt "$tmp/d.glb" "$here/../../assets/drone/avionics.glb" --level medium
