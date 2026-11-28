import base64
import io

import cv2
import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

import app as stargaze

client = TestClient(stargaze.app)


def dark_sky(width=800, height=600):
    return np.full((height, width, 3), 6, np.uint8)


def add_star(sky, x, y, radius=4):
    cv2.circle(sky, (x, y), radius, (255, 255, 255), -1)


def add_patch(sky, x, y, size, colour):
    cv2.ellipse(sky, (x, y), size, 0, 0, 360, colour, -1)


def upload(rgb):
    buffer = io.BytesIO()
    Image.fromarray(rgb).save(buffer, format="PNG")
    return client.post("/api/detect", files={"file": ("sky.png", buffer.getvalue(), "image/png")})


def kinds(response):
    return sorted(f["kind"] for f in response.json()["features"])


def returned_image(response):
    data = response.json()["image"].split(",", 1)[1]
    return Image.open(io.BytesIO(base64.b64decode(data)))


def test_finds_each_star_in_a_dark_sky():
    sky = dark_sky()
    for x in (100, 250, 400, 550, 700):
        add_star(sky, x, 300)
    response = upload(sky)
    assert response.status_code == 200
    assert response.json()["night_sky"]
    assert response.json()["found"] == 5
    assert kinds(response) == ["star"] * 5
    assert response.json()["image"].startswith("data:image/jpeg;base64,")


def test_soft_faint_stars_on_a_grainy_sky_are_found():
    rng = np.random.default_rng(1)
    height, width = 600, 800
    sky = rng.normal(12, 4, (height, width)).clip(0, 255)
    rows, cols = np.mgrid[0:height, 0:width]
    spots = [(x, y) for x in range(80, 800, 160) for y in (150, 450)]
    for number, (x, y) in enumerate(spots):
        peak = 90 + 15 * number
        sky += peak * np.exp(-((cols - x) ** 2 + (rows - y) ** 2) / (2 * 1.3**2))
    grey = sky.clip(0, 255).astype(np.uint8)
    response = upload(np.dstack([grey] * 3))
    assert kinds(response) == ["star"] * len(spots)


def test_a_satellite_trail_isnt_a_star():
    sky = dark_sky()
    cv2.line(sky, (100, 100), (600, 400), (255, 255, 255), 2)
    assert upload(sky).json()["found"] == 0


def test_patches_are_told_apart_by_size_brightness_and_colour():
    sky = dark_sky()
    add_patch(sky, 220, 300, (130, 80), (150, 150, 140))
    add_patch(sky, 560, 150, (70, 45), (180, 60, 200))
    add_patch(sky, 600, 470, (60, 40), (100, 100, 100))
    assert kinds(upload(sky)) == ["galaxy core", "nebula", "star cluster"]


def test_a_lone_star_with_a_glow_gets_one_box():
    sky = dark_sky()
    cv2.circle(sky, (400, 300), 45, (110, 110, 110), -1)
    add_star(sky, 400, 300)
    assert kinds(upload(sky)) == ["star"]


def test_a_bright_core_isnt_counted_as_a_star_of_its_own():
    sky = dark_sky()
    add_patch(sky, 400, 300, (130, 80), (150, 150, 140))
    add_star(sky, 400, 300)
    assert kinds(upload(sky)) == ["galaxy core"]


def test_a_star_beside_a_nebula_keeps_its_own_box():
    sky = dark_sky()
    add_patch(sky, 400, 300, (70, 45), (180, 60, 200))
    add_star(sky, 450, 300)
    assert kinds(upload(sky)) == ["nebula", "star"]


def test_biggest_come_first_and_the_rest_are_only_counted(monkeypatch):
    monkeypatch.setattr(stargaze, "max_features", 3)
    sky = dark_sky()
    for number, x in enumerate(range(60, 760, 70)):
        add_star(sky, x, 300, radius=4 + number % 4)
    body = upload(sky).json()
    assert body["found"] == 10
    assert [f["number"] for f in body["features"]] == [1, 2, 3]
    widths = [f["width"] for f in body["features"]]
    assert widths == sorted(widths, reverse=True)
    assert "3 biggest" in body["message"]


def test_a_daylight_photo_is_turned_away():
    body = upload(np.full((300, 400, 3), 200, np.uint8)).json()
    assert body["night_sky"] is False
    assert body["found"] == 0
    assert "night sky" in body["message"]


def test_an_empty_night_says_nothing_stood_out():
    body = upload(dark_sky()).json()
    assert body["night_sky"] and body["found"] == 0
    assert body["message"].startswith("Nothing stood out")


def test_a_file_that_isnt_an_image_gets_400():
    response = client.post("/api/detect", files={"file": ("notes.txt", b"not a picture", "text/plain")})
    assert response.status_code == 400


def test_an_upload_over_the_size_cap_gets_413(monkeypatch):
    monkeypatch.setattr(stargaze, "max_upload_bytes", 100)
    assert upload(dark_sky()).status_code == 413


def test_an_image_with_too_many_pixels_is_refused_before_decoding(monkeypatch):
    monkeypatch.setattr(stargaze, "max_pixels", 1000)
    assert upload(dark_sky()).status_code == 413


def test_big_photos_are_shrunk_first():
    sky = np.full((300, 4000, 3), 6, np.uint8)
    assert max(returned_image(upload(sky)).size) == stargaze.max_side


def test_a_number_tag_at_the_top_edge_stays_in_the_picture():
    assert stargaze.tag_top(0, 20) == 0
    assert stargaze.tag_top(50, 20) == 30
    sky = dark_sky()
    add_star(sky, 100, 2)
    assert upload(sky).json()["found"] == 1


def test_only_the_page_files_are_served():
    assert client.get("/").status_code == 200
    assert "<html" in client.get("/").text
    assert client.get("/script.js").status_code == 200
    assert client.get("/style.css").status_code == 200
    for name in ("app.py", "requirements.txt", "README.md", ".gitignore"):
        assert client.get(f"/{name}").status_code == 404
