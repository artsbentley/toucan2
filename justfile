# Download firmware from the latest main build, waiting if it is still running.
download:
    python3 scripts/firmware.py download

# Wait for the left bootloader and flash it. Use 'local' for the latest download.
flash-left $source="latest":
    python3 scripts/firmware.py left "$source"

# Wait for the right bootloader and flash it. Use 'local' for the latest download.
flash-right $source="latest":
    python3 scripts/firmware.py right "$source"
