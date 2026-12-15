#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Run ON the Force, as root, from a folder that holds ssd-exec.sh and rpi-audio-ssd-exec.service:
#   sh install.sh             install and start it
#   sh install.sh uninstall   stop it and remove it
#
# The script goes to /data (persistent). The unit goes into the root file system (/usr/lib/systemd/system), because systemd reads
# its units before /etc's overlay is mounted, so a unit there is not seen at boot. The root is read-only: it is remounted
# writable for the two file operations and put back. A firmware update replaces the root, so run this again afterwards.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
DATA=/data/rpi-audio-ssd-exec
UNIT=rpi-audio-ssd-exec.service
UDIR=/usr/lib/systemd/system
die() { echo "ERROR: $*" >&2; exit 1; }
rw() { mount -o remount,rw / || die "cannot remount / writable"; }
ro() { mount -o remount,ro / || echo "WARNING: could not put / back to read-only; run: mount -o remount,ro /" >&2; }

case "${1:-install}" in
install)
    [ -f "$HERE/ssd-exec.sh" ] && [ -f "$HERE/$UNIT" ] || die "ssd-exec.sh and $UNIT must be next to install.sh"
    mkdir -p "$DATA" && cp "$HERE/ssd-exec.sh" "$DATA/ssd-exec.sh" && chmod 755 "$DATA/ssd-exec.sh" || die "cannot write $DATA"
    rw
    cp "$HERE/$UNIT" "$UDIR/$UNIT.new" && mv "$UDIR/$UNIT.new" "$UDIR/$UNIT" &&
        ln -sf "../$UNIT" "$UDIR/multi-user.target.wants/$UNIT"
    rc=$?
    sync; ro
    [ $rc = 0 ] || die "could not write the unit"
    systemctl daemon-reload && systemctl restart "$UNIT" || die "could not start $UNIT"
    echo "installed; state: $(systemctl is-active $UNIT)"
    ;;
uninstall)
    systemctl stop "$UNIT" 2>/dev/null
    rw
    rm -f "$UDIR/multi-user.target.wants/$UNIT" "$UDIR/$UNIT"
    sync; ro
    systemctl daemon-reload
    rm -rf "$DATA"
    echo "removed (drives already remounted exec stay that way until the next reboot or replug)"
    ;;
*) die "usage: sh install.sh [install|uninstall]" ;;
esac
