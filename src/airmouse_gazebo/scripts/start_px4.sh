#!/bin/bash
# Run a stock PX4 SITL build with the AirMouse airframe, without modifying the
# PX4 source tree: the ROMFS is copied into a private run directory and the
# airframe file is added there.
#   start_px4.sh <run_dir>      (PX4_AUTOPILOT_DIR defaults to ~/PX4-Autopilot)
set -e
PX4_DIR=${PX4_AUTOPILOT_DIR:-$HOME/PX4-Autopilot}
BUILD=$PX4_DIR/build/px4_sitl_default
RUN=${1:?usage: start_px4.sh <run_dir>}
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
AIRFRAME=$HERE/../px4/22100_airmouse_ign
[ -f "$AIRFRAME" ] || AIRFRAME=$HERE/../../share/airmouse_gazebo/px4/22100_airmouse_ign
[ -x "$BUILD/bin/px4" ] || { echo "PX4 SITL not built: run 'make px4_sitl_default' in $PX4_DIR"; exit 1; }
rm -rf "$RUN"
mkdir -p "$RUN"
cp -r "$BUILD/etc" "$RUN/etc"
cp "$AIRFRAME" "$RUN/etc/init.d-posix/airframes/"
cd "$RUN"
export PATH="$BUILD/bin:$PATH"
export PX4_SYS_AUTOSTART=22100 PX4_SIMULATOR=ignition PX4_SIM_MODEL=airmouse_ign
exec "$BUILD/bin/px4" -d -i "${PX4_INSTANCE:-0}" -w "$RUN" "$RUN"
