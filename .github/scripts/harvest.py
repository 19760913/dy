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

def main():
    url = subprocess.check_output(
        ["yt-dlp", "-f", "231", "-g", VIDEO_URL],
        text=True, stderr=subprocess.DEVNULL, timeout=60,
    ).strip().splitlines()[0]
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
