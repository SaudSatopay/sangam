"""Screenshot the SANGAM prototype for the deck: headless Chrome, 1440x900 at 1.6x, preset URLs (no saved demo state touched)."""
import subprocess, sys, tempfile, shutil
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
APP = (HERE.parent / "app" / "index.html").resolve()
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
SHOTS = {
    "shot-rep": "preset=rep",
    "shot-head": "preset=head&day=0&accept=1",
    "shot-account": "preset=account",
    "shot-engine": "preset=engine",
}
W, H = 1440, 900
for name, q in (SHOTS.items() if len(sys.argv) < 2 else [(k, v) for k, v in SHOTS.items() if k in sys.argv[1:]]):
    tmp = Path(tempfile.mkdtemp(prefix="sh"))
    out = HERE / "assets" / f"{name}.png"
    url = APP.as_uri() + "?" + q
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--window-size={W},{H}",
                    "--force-device-scale-factor=1.6", "--virtual-time-budget=4000", f"--user-data-dir={tmp}",
                    f"--screenshot={out}", url], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
    shutil.rmtree(tmp, ignore_errors=True)
    im = Image.open(out); print(name, im.size, round(out.stat().st_size / 1024), "KB")
