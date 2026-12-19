import os, sys, subprocess
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
BROWSERS = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"]
b = next((p for p in BROWSERS if os.path.exists(p)), None)
url, out = sys.argv[1], sys.argv[2]
size = sys.argv[3] if len(sys.argv) > 3 else "1440,920"
subprocess.run([b, "--headless=new", "--disable-gpu", "--mute-audio", "--hide-scrollbars",
                "--user-data-dir=" + os.path.join(ROOT, "_qa", ".profile"),
                f"--window-size={size}", "--virtual-time-budget=1800",
                "--screenshot=" + out, "file:///" + url.replace(os.sep, "/")],
               check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print(out)
