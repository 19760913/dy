#!/usr/bin/env python3
"""Harvest QR-code nodes from 不良林 24h YouTube livestream into dylj.
Runs in GitHub Actions (ubuntu-latest): yt-dlp + ffmpeg + opencv installed
by the workflow. Captures ~45s, decodes QR codes, appends only nodes not
already in dylj, one per line. Prints NEW= / TOTAL= for the workflow log.
"""
import os, subprocess, sys
import cv2

VIDEO_URL = "https://www.youtube.com/watch?v=FS7IPxmfEms"
NODE_FILE = "dylj"
SECONDS = int(os.environ.get("HARVEST_SECONDS", "45"))
# Try the web client first (231 = 480p video-only, as before), then the
# Android player client, which uses a different API and different itags
# (94 = 480p, 93 = 360p) and often does not hit YouTube's "Sign in to
# confirm you're not a bot" check that datacenter IPs get on the web
# client. A single hard-coded format/client fails the whole run, so fall
# back through (client, format) pairs.
ATTEMPTS = [
    (None, "231"), (None, "230"), (None, "best"),
    ("android", "94"), ("android", "93"), ("android", "best"),
    ("android", "95"), ("ios", "best"),
]


def get_stream_url():
    for client, sel in ATTEMPTS:
        cmd = ["yt-dlp", "--js-runtimes", "node"]
        if client:
            cmd += ["--extractor-args", f"youtube:player_client={client}"]
        cmd += ["-f", sel, "-g", VIDEO_URL]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        if proc.returncode == 0 and proc.stdout.strip():
            url = proc.stdout.strip().splitlines()[-1]
            print(f"format ok: client={client} format={sel}")
            return url
        print(f"format failed: client={client} format={sel}: {(proc.stderr or '').strip()[-300:]}")
    # Diagnose: list what YouTube actually offers from this runner.
    for client in (None, "android"):
        args = ["yt-dlp", "--js-runtimes", "node"]
        if client:
            args += ["--extractor-args", f"youtube:player_client={client}"]
        args += ["-F", VIDEO_URL]
        proc = subprocess.run(args, capture_output=True, text=True, timeout=90)
        print(f"yt-dlp -F output (client={client}):")
        print(proc.stdout[-1500:])
        print(proc.stderr[-1500:])
    raise SystemExit("no usable stream format from yt-dlp")


def main():
    print("yt-dlp version:", subprocess.run(
        ["yt-dlp", "--version"], capture_output=True, text=True, timeout=30
    ).stdout.strip())
    url = get_stream_url()
    existing = []
    if os.path.exists(NODE_FILE):
        existing = [l.rstrip("\n") for l in open(NODE_FILE, encoding="utf-8") if l.strip()]
    seen = set(existing)
    detector = cv2.QRCodeDetector()
    new_nodes = []
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", url,
             "-t", str(SECONDS), "-vf", "fps=1",
             os.path.join(td, "f_%02d.jpg")],
            check=False, timeout=SECONDS + 60,
        )
        for name in sorted(os.listdir(td)):
            img = cv2.imread(os.path.join(td, name))
            if img is None:
                continue
            data, _, _ = detector.detectAndDecode(img)
            if data and data.startswith(("ss://", "vmess://", "vless://", "trojan://")) and data not in seen:
                seen.add(data)
                new_nodes.append(data)
    if new_nodes:
        with open(NODE_FILE, "a", encoding="utf-8") as f:
            for node in new_nodes:
                f.write(node + "\n")
    print(f"NEW={len(new_nodes)} TOTAL={len(existing) + len(new_nodes)}")
    for node in new_nodes:
        print(node)


if __name__ == "__main__":
    main()
