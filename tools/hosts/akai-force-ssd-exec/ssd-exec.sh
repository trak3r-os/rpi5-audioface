#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Keeps external drives usable for MPC's "VST2 Plugins" folder.
#
# The Force's mount daemon mounts external drives "nosuid,nodev,noexec", and a plugin .so cannot be mapped from a noexec
# mount. This loop remounts, with exec, every drive mounted directly under /media that is noexec and has a "VST2 Plugins"
# folder at its root. It touches nothing else: only that one mount flag, drives without the folder, and the internal storage
# (az01-internal*, acvs-synths) are left alone. Idempotent; a drive plugged in later is picked up on the next pass.
#
# SSD_EXEC_MOUNTS, SSD_EXEC_PREFIX and SSD_EXEC_ONCE exist for tests (a mount table to read; a root for the folder checks; one pass,
# printing instead of mounting).
MOUNTS=${SSD_EXEC_MOUNTS:-/proc/mounts}
INTERVAL=${SSD_EXEC_INTERVAL:-5}

pass() {
    awk '$2 ~ "^/media/[^/]+$" && $4 ~ /(^|,)noexec(,|$)/ { print $2 }' "$MOUNTS" | while IFS= read -r mp; do
        mp=$(printf '%b' "$mp")                      # /proc/mounts writes a space as \040
        case "$mp" in /media/az01-internal|/media/az01-internal-*|/media/acvs-synths) continue ;; esac
        [ -d "${SSD_EXEC_PREFIX:-}$mp/VST2 Plugins" ] || continue
        if [ -n "${SSD_EXEC_ONCE:-}" ]; then echo "would remount exec: $mp"; else mount -o remount,exec "$mp" 2>/dev/null; fi
    done
}

if [ -n "${SSD_EXEC_ONCE:-}" ]; then pass; exit 0; fi
while :; do pass; sleep "$INTERVAL"; done
