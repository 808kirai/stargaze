import base64
import io
from pathlib import Path

import cv2
import numpy as np
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from PIL import Image, ImageOps, UnidentifiedImageError

here = Path(__file__).parent

# limits checked before an upload is decoded
max_upload_bytes = 15 * 1024 * 1024
max_pixels = 40_000_000
# big photos are shrunk to this long side first so a check stays quick
max_side = 2000
# only the biggest features get a box, the rest are counted
max_features = 60

# anything wider than this is glow, not a star
star_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25))
# how far above the sky around it a point has to be, at least
min_star_lift = 30

# box colours in rgb, the page shows the same ones next to the list
colours = {
    "star": (134, 239, 172),
    "star cluster": (103, 232, 249),
    "nebula": (240, 171, 252),
    "galaxy core": (253, 186, 116),
}

# only the page's own files are served, never the rest of the folder
page_files = {"index.html", "style.css", "script.js"}

app = FastAPI(title="stargaze")

# the copy of the page on github pages talks to a server running on the visitor's machine
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://808kirai.github.io"],
    allow_methods=["POST"],
)


def load_image(data):
    try:
        with Image.open(io.BytesIO(data)) as img:
            if img.width * img.height > max_pixels:
                raise HTTPException(413, "That image has too many pixels. Try one under 40 megapixels.")
            # a jpeg can be decoded at a smaller size straight away
            img.draft("RGB", (max_side, max_side))
            img = ImageOps.exif_transpose(img).convert("RGB")
    except Image.DecompressionBombError:
        raise HTTPException(413, "That image has too many pixels. Try one under 40 megapixels.") from None
    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(400, "That file isn't an image Stargaze can read. Try a JPG or PNG.") from None
    img.thumbnail((max_side, max_side))
    return np.array(img)


def looks_like_night_sky(gray):
    # most of a sky photo is dark, and it's dark on average
    return np.mean(gray < 45) >= 0.35 and gray.mean() <= 75


def outlines(mask):
    found, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    return found


def inside(point, box):
    x, y, w, h = box
    return x <= point[0] <= x + w and y <= point[1] <= y + h


def centre(box):
    x, y, w, h = box
    return x + w / 2, y + h / 2


def find_stars(gray, total):
    smooth = cv2.GaussianBlur(gray, (3, 3), 0)
    # a star stands out from the sky right around it, so the wide glow of nebulae and galaxies is taken away first
    points = cv2.morphologyEx(smooth, cv2.MORPH_TOPHAT, star_kernel)
    # how grainy the sky is, from the middle of the spread so the stars themselves don't count
    noise = 1.4826 * np.median(np.abs(smooth.astype(np.int16) - np.median(smooth)))
    _, mask = cv2.threshold(points, max(min_star_lift, 6 * noise), 255, cv2.THRESH_BINARY)
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    stars = []
    for x, y, w, h, area in stats[1:].tolist():
        if not 3 <= area <= total * 0.003:
            continue
        # a star fills most of a squarish box, trails and streaks don't
        if max(w, h) <= 2 * min(w, h) and area >= 0.45 * w * h:
            stars.append({"kind": "star", "box": (x, y, w, h), "area": area})
    return stars


def find_features(rgb):
    """returns none when the photo isn't a night sky, otherwise every feature found, biggest first"""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    if not looks_like_night_sky(gray):
        return None
    saturation = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)[:, :, 1]
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    total = gray.size

    # faint glowing patches, guessed from size, brightness and colour
    patches = []
    _, faint = cv2.threshold(blurred, 75, 255, cv2.THRESH_BINARY)
    for outline in outlines(faint):
        area = cv2.contourArea(outline)
        if not total * 0.005 < area < total * 0.7:
            continue
        mask = np.zeros(gray.shape, np.uint8)
        cv2.drawContours(mask, [outline], -1, 255, -1)
        brightness = cv2.mean(gray, mask=mask)[0]
        colour = cv2.mean(saturation, mask=mask)[0]
        if area > total * 0.04 and brightness > 90:
            kind = "galaxy core"
        elif colour > 35:
            kind = "nebula"
        else:
            kind = "star cluster"
        patches.append({"kind": kind, "box": cv2.boundingRect(outline), "area": area})

    stars = find_stars(gray, total)

    # a patch around just one star is that star's own glow, so it gets one box
    for patch in list(patches):
        within = [s for s in stars if inside(centre(s["box"]), patch["box"])]
        if len(within) != 1:
            continue
        if patch["kind"] == "star cluster":
            patches.remove(patch)
        elif near_middle(within[0]["box"], patch["box"]):
            stars.remove(within[0])

    return sorted(patches + stars, key=lambda f: f["area"], reverse=True)


def near_middle(star_box, patch_box):
    # a star right in the middle of a galaxy or nebula is its bright core, one off to the side is its own thing
    star_x, star_y = centre(star_box)
    patch_x, patch_y = centre(patch_box)
    return abs(star_x - patch_x) < patch_box[2] / 6 and abs(star_y - patch_y) < patch_box[3] / 6


def tag_top(y, tag_height):
    # the number sits above the box, or just inside it when the box touches the top edge
    return y - tag_height if y >= tag_height else y


def draw(rgb, features):
    out = rgb.copy()
    long_side = max(rgb.shape[:2])
    line = max(1, round(long_side / 700))
    # tags stay small next to tiny stars but readable on a big photo
    scale = max(0.35, long_side / 3000)
    weight = max(1, line - 1)
    font = cv2.FONT_HERSHEY_SIMPLEX
    for number, feature in enumerate(features, start=1):
        x, y, w, h = feature["box"]
        colour = colours[feature["kind"]]
        cv2.rectangle(out, (x, y), (x + w, y + h), colour, line)
        tag = str(number)
        (text_w, text_h), _ = cv2.getTextSize(tag, font, scale, weight)
        pad = max(2, line)
        top = tag_top(y, text_h + 2 * pad)
        cv2.rectangle(out, (x, top), (x + text_w + 2 * pad, top + text_h + 2 * pad), colour, -1)
        cv2.putText(out, tag, (x + pad, top + text_h + pad), font, scale, (3, 7, 18), weight, cv2.LINE_AA)
    return out


def as_data_url(rgb):
    buffer = io.BytesIO()
    Image.fromarray(rgb).save(buffer, format="JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


def describe(found, shown):
    if found == 0:
        return "Nothing stood out. Try a photo with brighter stars or a longer exposure."
    if found > shown:
        return f"Found {found} features. The {shown} biggest are boxed."
    return f"Found {found} feature." if found == 1 else f"Found {found} features."


def hex_colour(rgb):
    return "#{:02x}{:02x}{:02x}".format(*rgb)


@app.post("/api/detect")
def detect(file: UploadFile = File(...)):
    data = file.file.read(max_upload_bytes + 1)
    if len(data) > max_upload_bytes:
        raise HTTPException(413, "That image is over 15 MB. Try a smaller one.")
    rgb = load_image(data)
    features = find_features(rgb)
    if features is None:
        return {
            "night_sky": False,
            "found": 0,
            "features": [],
            "message": "This doesn't look like a night sky. Try a photo taken in the dark.",
            "image": as_data_url(rgb),
        }
    shown = features[:max_features]
    return {
        "night_sky": True,
        "found": len(features),
        "features": [
            {
                "number": number,
                "kind": f["kind"],
                "colour": hex_colour(colours[f["kind"]]),
                "x": f["box"][0],
                "y": f["box"][1],
                "width": f["box"][2],
                "height": f["box"][3],
            }
            for number, f in enumerate(shown, start=1)
        ],
        "message": describe(len(features), len(shown)),
        "image": as_data_url(draw(rgb, shown)),
    }


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(here / "index.html")


@app.get("/{name}", include_in_schema=False)
def page_file(name: str):
    if name not in page_files:
        raise HTTPException(404)
    return FileResponse(here / name)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8001)
