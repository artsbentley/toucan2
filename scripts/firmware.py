"""Download Toucan2 firmware and optionally flash one half on macOS."""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from tempfile import mkdtemp

REPO = "artsbentley/toucan2"
IMAGES = {side: f"toucan2_36_{side}.uf2" for side in ("left", "right")}
DOWNLOADS = Path.home() / "Downloads"
VOLUMES = Path("/Volumes")


def download(filename):
    args = ["gh", "run", "list", "-R", REPO, "--workflow", "build.yml", "--branch", "main",
            "--limit", "1", "--json", "databaseId,status,conclusion"]
    runs = json.loads(subprocess.check_output(args))
    if not runs:
        raise ValueError("No main firmware build found.")
    run = runs[0]
    run_id = str(run["databaseId"])
    if run["status"] != "completed":
        subprocess.run(["gh", "run", "watch", run_id, "-R", REPO, "--exit-status"], check=True)
    elif run["conclusion"] != "success":
        raise ValueError(f"Latest main build {run_id}: {run['conclusion']}; not using an older build.")
    DOWNLOADS.mkdir(exist_ok=True)
    dest = Path(mkdtemp(prefix=f"firmware-{run_id}-", dir=DOWNLOADS))
    try:
        subprocess.run(["gh", "run", "download", run_id, "-R", REPO, "--name", "firmware",
                        "--dir", dest], check=True)
        if not (dest / filename).is_file():
            raise ValueError(f"Build {run_id} did not contain {filename}.")
    except BaseException:
        shutil.rmtree(dest)
        raise
    print(f"Downloaded build {run_id} to {dest}", flush=True)
    return dest / filename


def latest_local(side):
    filename = IMAGES[side]
    files = [f for f in DOWNLOADS.glob(f"firmware*/{filename}") if f.is_file()]
    if not files:
        raise ValueError(f"No downloaded {filename} found; run just flash-{side} to fetch it.")
    return max(files, key=lambda f: f.stat().st_mtime_ns)


def bootloaders():
    found = []
    for volume in VOLUMES.iterdir():
        if not volume.is_mount():
            continue
        try:
            lines = (volume / "INFO_UF2.TXT").read_text(errors="replace").splitlines()
        except (FileNotFoundError, NotADirectoryError, PermissionError):
            continue
        if any(line.strip() in {"Board-ID: nRF52840-SeeedXiao-v1",
                                "Board-ID: nRF52840-SeeedXiaoSense-v1",
                                "Model: Seeed XIAO nRF52840"} for line in lines):
            found.append(volume)
    return found


def flash(firmware, side):
    # A failed or incomplete local download must not arm the watcher.
    with firmware.open("rb") as src:
        if src.read(8) != b"UF2\nWQ]\x9e" or firmware.stat().st_size % 512:
            raise ValueError(f"Not a complete-block UF2: {firmware}")
    print(f"Ready: {firmware}\nWith only the {side.upper()} half connected by USB, "
          f"hold Space and tap the {side} outer thumb."
          "\nWaiting for its bootloader (Ctrl-C to cancel)…", flush=True)
    while True:
        targets = bootloaders()
        if len(targets) > 1:
            raise ValueError("Multiple XIAO bootloaders mounted. Nothing flashed.")
        if targets:
            target = targets[0] / firmware.name
            print(f"Copying to {target}…", flush=True)
            shutil.copyfile(firmware, target)
            print(f"{side.capitalize()} firmware copied. The keyboard should reboot automatically.")
            return
        time.sleep(0.5)


def main(action, mode="latest"):
    if action == "download":
        download(IMAGES["left"])  # Extracts the entire artifact.
        return
    if action not in IMAGES or mode not in ("latest", "local"):
        raise ValueError("Use just flash-left or just flash-right, optionally followed by local.")
    if bootloaders():
        raise ValueError(f"A XIAO bootloader is already mounted. Exit it and rerun before entering the {action} bootloader.")
    firmware = download(IMAGES[action]) if mode == "latest" else latest_local(action)
    flash(firmware, action)


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
    except KeyboardInterrupt:
        sys.exit(130)
