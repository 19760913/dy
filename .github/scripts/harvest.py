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
# Try specific itags first (231 = 480p video-only, as before), then generic
# selectors. A single hard-coded format fails the whole run when YouTube
# serves a different format list (e.g. from a datacenter IP), so fall back.
FORMAT_SELECTORS = ["231", "230", "229", "bv[height<=720]", "bv[height<=480]", "best[height<=720]", "best"]


def get_stream_url():
    for sel in FORMAT_SELECTORS:
        cmd = ["yt-dlp", "--js-runtimes", "node", "-f", sel, "-g", VIDEO_URL]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        if proc.returncode == 0 and proc.stdout.strip():
            url = proc.stdout.strip().splitlines()[0]
            print(f"format ok: {sel}")
            return url
        print(f"format failed: {sel}: {(proc.stderr or '').strip()[-300:]}")
    # Diagnose: list what YouTube actually offers from this runner.
    proc = subprocess.run(
        ["yt-dlp", "--js-runtimes", "node", "-F", VIDEO_URL],
        capture_output=True, text=True, timeout=90,
    )
    print("yt-dlp -F output:")
    print(proc.stdout[-2000:])
    print(proc.stderr[-2000:])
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
