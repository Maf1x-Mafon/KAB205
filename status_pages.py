"""Offline, origin-independent tab icon and the bare guest response."""
from base64 import b64encode

_SVG = b'''<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 16 16">
<style>svg{color:#747980}@media(prefers-color-scheme:dark){svg{color:#bdc1c6}}</style>
<g fill="none" stroke="currentColor" stroke-width="1.3">
<circle cx="8" cy="8" r="6.65"/>
<ellipse cx="8" cy="8" rx="2.85" ry="6.65"/>
<path d="M1.4 8h13.2"/>
</g></svg>'''
GLOBE = '<link rel="icon" type="image/svg+xml" sizes="any" href="data:image/svg+xml;base64,' + b64encode(_SVG).decode('ascii') + '">'

BAD_REQUEST = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>400 Bad Request</title>
""" + GLOBE + """
<style>
body{margin:0 min(1.6vw,26px);text-align:center;color:#000;background:#fff;font-family:"Times New Roman","Nimbus Roman",serif;font-size:clamp(18px,3.5vw,56px)}
h1{margin:.31em auto .59em;font-size:min(10.8vw,2em);line-height:1.17}
hr{margin:0 0 .5em;border:.06em inset #eee}
</style></head>
<body><h1>400 Bad Request</h1><hr>nginx"""
