#!/usr/bin/env python3
"""Make frozen-angle QA harnesses for task-4 joint-gap diagnosis."""
import os, re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC = os.path.join(ROOT, "index.html")
OUT = os.path.join(ROOT, "_qa")
os.makedirs(OUT, exist_ok=True)

def make(tag, css_rules):
    html = open(SRC, encoding="utf-8").read()
    css = ["<style id='qa-freeze'>",
           "*,*::before,*::after{animation:none!important;transition:none!important;}",
           ".char{--dx:0px!important;--lean:0deg!important;}",
           ".body{translate:0 0!important;rotate:0deg!important;scale:1!important;}",
           ".part--arm-back{opacity:0!important;}",
           *[f"{sel}{{{body}}}" for sel, body in css_rules],
           "</style>"]
    inject = '<base href="file:///D:/Lumina-Animate/task-4/">' + "".join(css)
    html = re.sub(r"<head>", "<head>" + inject, html, count=1)
    path = os.path.join(OUT, f"gap-{tag}.html")
    open(path, "w", encoding="utf-8").write(html)
    return path

STATES = {
    "idle": [],
    "girl-l52": [(".char--girl .arm--l", "rotate:52deg!important;")],
    "girl-l62": [(".char--girl .arm--l", "rotate:62deg!important;")],
    "girl-pat": [(".char--girl .arm--l", "rotate:42deg!important;"),
                 (".char--girl .arm--r", "rotate:-42deg!important;")],
    "girl-startle": [(".char--girl .arm--l", "rotate:62deg!important;"),
                     (".char--girl .arm--r", "rotate:-62deg!important;")],
    "girl-walk": [(".char--girl .leg--l", "rotate:8deg!important;translate:-1px 0!important;"),
                  (".char--girl .leg--r", "rotate:-7deg!important;translate:1px 0!important;")],
    "girl-walk-both": [(".char--girl .leg--l", "rotate:8deg!important;"),
                       (".char--girl .leg--r", "rotate:-8deg!important;"),
                       (".char--girl .arm--l", "rotate:-7deg!important;"),
                       (".char--girl .arm--r", "rotate:7deg!important;")],
    "boy-up": [(".char--boy .arm--l", "rotate:118deg!important;"),
               (".char--boy .arm--r", "rotate:-118deg!important;")],
    "boy-pat": [(".char--boy .arm--l", "rotate:42deg!important;"),
                (".char--boy .arm--r", "rotate:-42deg!important;")],
    "boy-walk": [(".char--boy .leg--l", "rotate:8deg!important;"),
                 (".char--boy .leg--r", "rotate:-7deg!important;")],
}

if __name__ == "__main__":
    for tag, rules in STATES.items():
        print(make(tag, rules))
