Stargaze

Stargaze finds the stars, nebulae and galaxy cores in a night sky photo. Pick a photo, drop one on the page or take one with your camera. It comes back with every find boxed and numbered, and a catalogue beside it saying what each number is, how big it is and where it sits.

I built this to try mixing computer vision with an interactive web page. There's no trained model behind it. It's classical image processing with OpenCV, so the labels are rough guesses from brightness, size and colour, not a real classification.


How it works

- It first checks the photo is a night sky. Most of it has to be dark, otherwise it says so and stops
- Stars are small round points that stand out from the sky right around them. A top-hat filter takes away the wide glow of nebulae and galaxies first, so a star in front of a nebula is still found
- How bright a star has to be follows how grainy the photo is, so faint stars on a clean photo count and noise on a grainy one doesn't
- Glowing patches bigger than a star are sorted by one simple rule. Big and bright is a galaxy core, colourful is a nebula, anything else is a star cluster
- A patch around a single star is that star's own glow, so it gets one box. A star right in the middle of a galaxy is its core, not a second find
- Thin streaks like satellite trails are left out
- Photos are shrunk to 2000 pixels on the long side first. The 60 biggest finds are boxed and the rest are only counted


Run it

You need Python 3.12 or newer.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

On macOS or Linux activate with `source .venv/bin/activate` instead. Then open http://127.0.0.1:8001 in your browser. The same server serves the page and checks the photos, and it only listens on your own machine.


Tests

```
pip install -r requirements-dev.txt
python -m pytest -q
```

The tests draw made up skies with OpenCV, so there are no photos in the repo. GitHub Actions runs them and ruff on every push.


API

`POST /api/detect` takes a photo in a form field called `file` and returns JSON.

- `night_sky` - false when the photo didn't look like a night sky
- `found` - how many features were found in total
- `features` - the boxed ones, biggest first, each with its number, kind, box colour, position and size in pixels
- `message` - a short line to show the person
- `image` - the photo with the boxes drawn on, as a JPEG data URL

A file that isn't an image gets a 400. One over 15 MB or 40 megapixels gets a 413.


Limits

- It doesn't know any real star catalogue, so it can't name a star or tell a planet from a star
- Light pollution, the moon or clouds can make a photo too bright to count as a night sky
- Hot pixels on a long exposure can show up as faint stars


Files

- `app.py` - the FastAPI server, the detection and the drawing
- `index.html` - the page
- `style.css` - the look
- `script.js` - picking, dropping and taking photos, and the catalogue
- `tests/test_app.py` - tests for the detection, the upload limits and which files are served
- `requirements.txt` - what the server needs
- `requirements-dev.txt` - adds pytest and httpx2 for the tests
- `ruff.toml` - lint settings
- `.github/workflows/tests.yml` - the GitHub Actions run


Built with

Python, FastAPI, OpenCV, NumPy and Pillow on the server, and plain HTML, CSS and JavaScript on the page.
