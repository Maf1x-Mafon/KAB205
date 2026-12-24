"""Fetch the approved, ordered Google Noto Emoji GIF set for a built release."""
import base64
import json
from pathlib import Path
from urllib.request import urlopen

# Indices are stored in messages. Append only, never reorder.
SYMBOLS = "😀😃😄🤣🙂😉😍🤩😎🥳😴👏👍👋🙌💪🔥💯✨⭐🐱🐣🐼🚀😁😆😅😂😊😇🙃🥰😘😋😜🤪😝🤗🤭🤫🤔🫡🤐🤨😐😑😶😏😒🙄😬🤥😌😔🤤😷🤒🤕🥶🥸🤓😕🙁😯😲😳😦😧😨😢😭😱😖😣😞😩😫🥱😤😡😠🤯😺😸😹😻😼😽🙀😿😾💖💗💓💞💕💫💥🎉🎊"
out = Path(__file__).resolve().parents[1] / "dist" / "reactions.json"
if not out.parent.is_dir():
    raise SystemExit("Сначала выполните python build.py")
images = []
for symbol in SYMBOLS:
    url = f"https://fonts.gstatic.com/s/e/notoemoji/latest/{ord(symbol):x}/512.gif"
    with urlopen(url, timeout=30) as response:
        data = response.read(2_000_001)
    if not data.startswith((b"GIF87a", b"GIF89a")) or len(data) > 2_000_000:
        raise ValueError(symbol)
    images.append(base64.b64encode(data).decode("ascii"))
tmp = out.with_suffix(".tmp")
tmp.write_text(json.dumps(images), encoding="ascii")
tmp.replace(out)
