#!/usr/bin/env python3
"""Stáhne ze vzdáleného Grinmoon.zip jen vybrané soubory (HTTP Range), ne celých 2,1 GB.

python3 -I tools/fetch_grinmoon.py reference/grinmoon            texty + report.txt
python3 -I tools/fetch_grinmoon.py reference/grinmoon --images   navíc obrázky reportu (bez náhledů)
"""
import html
import io
import pathlib
import re
import sys
import urllib.request
import zipfile

URL = "https://pub-3cefa567f3264f86a869f765c25e4524.r2.dev/Grinmoon.zip"
TEXTS = {"Grinmoon/Readme.txt", "Grinmoon/Build/BUILD.txt", "Grinmoon/Report/Report.html"}


class RemoteFile(io.RawIOBase):
    def __init__(self, url):
        self.url, self.pos = url, 0
        with self._get(0, 0) as r:
            self.size = int(r.headers["Content-Range"].split("/")[1])

    def _get(self, a, b):
        req = urllib.request.Request(
            self.url, headers={"Range": f"bytes={a}-{b}", "User-Agent": "curl/8"})
        r = urllib.request.urlopen(req, timeout=60)
        if r.status != 206:
            raise SystemExit("Server nepodporuje Range, končím (stahoval by se celý ZIP).")
        return r

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = off + (0, self.pos, self.size)[whence]
        return self.pos

    def readinto(self, buf):
        if self.pos >= self.size or not len(buf):
            return 0
        with self._get(self.pos, min(self.size, self.pos + len(buf)) - 1) as r:
            data = r.read()
        buf[:len(data)] = data
        self.pos += len(data)
        return len(data)


def to_text(doc):
    doc = re.sub(r"(?is)<(script|style|svg)\b.*?</\1>", " ", doc)
    doc = re.sub(r"(?i)</?(p|div|li|h\d|tr|section|figure|figcaption|br|dt|dd)\b[^>]*>", "\n", doc)
    doc = html.unescape(re.sub(r"<[^>]+>", " ", doc))
    return re.sub(r"\s*\n\s*", "\n", re.sub(r"[ \t]+", " ", doc)).strip() + "\n"


def main():
    args = [a for a in sys.argv[1:] if a != "--images"]
    if len(args) != 1:
        raise SystemExit(__doc__)
    out = pathlib.Path(args[0]).resolve()
    images = "--images" in sys.argv
    out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BufferedReader(RemoteFile(URL), 1 << 20)) as z:
        count = 0
        for i in z.infolist():
            n = i.filename
            image = n.startswith("Grinmoon/Report/media/") and n.endswith(".webp") and "-thumb" not in n
            if n in TEXTS or (images and image):
                z.extract(i, out)
                count += 1
    report = (out / "Grinmoon/Report/Report.html").read_text("utf-8", "replace")
    (out / "report.txt").write_text(to_text(report), "utf-8")
    print(f"{count} souborů + report.txt -> {out}")


if __name__ == "__main__":
    main()
