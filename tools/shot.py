"""Screenshot a dashboard page and report console errors. Usage: python tools/shot.py docs/x/index.html out.png [width] [--crop]"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

src, out = Path(sys.argv[1]).resolve(), sys.argv[2]
width = int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3].isdigit() else 1280
crop = "--crop" in sys.argv
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": width, "height": 900}, device_scale_factor=2 if crop else 1)
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(src.as_uri()); pg.wait_for_timeout(400)
    pg.screenshot(path=out, full_page=not crop)
    print("errors:", errs or "none", "| height:", pg.evaluate("document.body.scrollHeight"))
    b.close()
