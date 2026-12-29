#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Downloads the photos listed in photos.tsv from Wikimedia Commons and crops them to 2560x1440 wallpapers in photos/out.
Needs python3-pil. Only the exact version of each photo that was reviewed is accepted. `fetch.py --sheet` also makes an overview."""
import hashlib, io, json, os, sys, time, urllib.error, urllib.parse, urllib.request
from PIL import Image, ImageCms, ImageDraw, ImageOps
Image.MAX_IMAGE_PIXELS = None
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); W, H = 2560, 1440
UA = {"User-Agent": "PaneOS-build/1.3 (https://github.com/adclose/paneos)"}
LICENSES = {"CC0": "https://creativecommons.org/publicdomain/zero/1.0/"}
for n in ("2.0", "3.0", "4.0"): LICENSES |= {f"CC BY {n}": f"https://creativecommons.org/licenses/by/{n}/", f"CC BY-SA {n}": f"https://creativecommons.org/licenses/by-sa/{n}/"}

def get(url):
    for wait in (5, 20, 60, 120, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r: return r.read()
        except (urllib.error.URLError, OSError) as e:
            if wait is None: raise
            print("  retrying:", e, flush=True); time.sleep(wait)

def rows():
    for l in open(os.path.join(HERE, "photos.tsv"), encoding="utf-8"):
        if l.strip() and not l.startswith("#"):
            r = dict(zip(("id", "name", "place", "region", "kind", "sha1", "author", "license", "x", "y"), l.rstrip("\n").split("\t"))); assert r["license"] in LICENSES, r; yield r

def crop(im, x, y):
    if im.info.get("icc_profile"):
        try: im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(im.info["icc_profile"])), ImageCms.createProfile("sRGB"), outputMode="RGB")
        except ImageCms.PyCMSError: pass
    return ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"), (W, H), Image.LANCZOS, centering=(x, y))

os.makedirs(os.path.join(OUT, "thumbs"), exist_ok=True); L = list(rows()); info = {}
for i in range(0, len(L), 25):
    q = urllib.parse.urlencode({"action": "query", "prop": "imageinfo", "iiprop": "url|sha1|size", "iiurlwidth": 3840, "format": "json", "formatversion": 2, "pageids": "|".join(r["id"] for r in L[i:i + 25])})
    info |= {str(p["pageid"]): p for p in json.loads(get("https://commons.wikimedia.org/w/api.php?" + q))["query"]["pages"]}
credits = []
for r in L:
    p = info[r["id"]]; ii = p["imageinfo"][0]; f = os.path.join(OUT, r["name"] + ".jpg")
    if ii["sha1"] != r["sha1"]: sys.exit(f"{r['name']}: the photo on Commons has changed; review it and update photos.tsv")
    if not os.path.exists(f):
        # a 3840-pixel copy is enough unless the picture is a wide panorama; then the original is needed for its height
        small = ii["width"] > 3840 and ii["height"] * 3840 / ii["width"] >= H; b = get(ii["thumburl"] if small else ii["url"])
        if not small and hashlib.sha1(b, usedforsecurity=False).hexdigest() != r["sha1"]: sys.exit(f"{r['name']}: damaged download")
        crop(Image.open(io.BytesIO(b)), float(r["x"]), float(r["y"])).save(f + ".part", "JPEG", quality=87, optimize=True, progressive=True); os.rename(f + ".part", f); time.sleep(1)
    Image.open(f).resize((472, 266), Image.LANCZOS).save(os.path.join(OUT, "thumbs", r["name"] + ".jpg"), "JPEG", quality=82)
    print(r["name"], os.path.getsize(f) // 1024, "KB", flush=True)
    credits.append({k: r[k] for k in ("name", "place", "region", "kind", "author", "license")} | {"license_url": LICENSES[r["license"]], "source": ii["descriptionurl"], "title": p["title"][5:]})
json.dump(credits, open(os.path.join(OUT, "credits.json"), "w"), ensure_ascii=False, indent=1)
with open(os.path.join(OUT, "CREDITS.md"), "w", encoding="utf-8") as c:
    c.write("# Photo credits\n\nPhotos from Wikimedia Commons, cropped and resized to 2560x1440 for PaneOS. Each keeps its own license; the cropped versions of\nCC BY-SA photos are under that same license.\n\n| Place | Photographer | License | Original |\n|---|---|---|---|\n")
    for x in credits: c.write(f"| {x['place']} | {x['author']} | [{x['license']}]({x['license_url']}) | [{x['title'].replace('|', '-')}]({x['source']}) |\n")
if "--sheet" in sys.argv:
    n = 24
    for s in range(0, len(L), n):
        part = L[s:s + n]; sheet = Image.new("RGB", (4 * 484, (len(part) + 3) // 4 * 296), "white"); d = ImageDraw.Draw(sheet)
        for k, r in enumerate(part):
            t = Image.open(os.path.join(OUT, r["name"] + ".jpg")).resize((480, 270), Image.LANCZOS); px, py = k % 4 * 484, k // 4 * 296; sheet.paste(t, (px, py)); d.text((px + 4, py + 274), r["name"], fill="black")
        sheet.save(os.path.join(HERE, f"sheet-{s // n + 1}.jpg"), quality=80)
