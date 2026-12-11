import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
pages = ["healthcare-claims", "nonprofit-outcomes", "retail-forecast", "ai-analytics-assistant"]
out = Path(sys.argv[1])
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    for name in pages:
        pg = b.new_page(viewport={"width": 1280, "height": 960}, device_scale_factor=2)
        pg.goto((Path("docs") / name / "index.html").resolve().as_uri())
        pg.add_style_tag(content=".findings, .lede { display: none !important; } .flow + .legend { display:none }")
        pg.evaluate("Object.values(Chart.instances).forEach(c => c.resize())"
                    if name != "ai-analytics-assistant" else "0")
        pg.wait_for_timeout(400)
        pg.screenshot(path=str(out / f"{name}-1-cover.png"))
        pg2 = b.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=1)
        pg2.goto((Path("docs") / name / "index.html").resolve().as_uri()); pg2.wait_for_timeout(400)
        pg2.screenshot(path=str(out / f"{name}-2-full.png"), full_page=True)
    b.close()
