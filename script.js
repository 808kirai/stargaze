// served by app.py the page uses its own server, on github pages it looks for one running on this machine
const api = (location.protocol === "http:" ? "" : "http://127.0.0.1:8001") + "/api/detect";
const max_upload_mb = 15;

const el = (id) => document.getElementById(id);
const file_input = el("file");
const choose_button = el("choose");
const camera_button = el("camera-button");
const capture_button = el("capture");
const camera_box = el("camera");
const video = el("video");
const status_line = el("status");
const plate = el("plate");
const empty = el("empty");
const picture = el("picture");
const catalog = el("catalog");
const list = el("features");

let stream = null;
let busy = false;

function say(text, tone = "") {
    status_line.textContent = text;
    status_line.dataset.tone = tone;
}

function set_busy(on) {
    busy = on;
    plate.setAttribute("aria-busy", on);
    for (const button of [choose_button, camera_button, capture_button, empty]) button.disabled = on;
}

// the plate shows one thing at a time, the empty chart, the camera or the checked photo
function view(name) {
    empty.hidden = name !== "empty";
    camera_box.hidden = name !== "camera";
    picture.hidden = name !== "picture";
}

async function check(file, name = file.name) {
    if (busy) return;
    if (!file.type.startsWith("image/")) return say("That file isn't an image. Try a JPG or PNG.", "bad");
    if (file.size > max_upload_mb * 1024 * 1024) return say(`That image is over ${max_upload_mb} MB. Try a smaller one.`, "bad");

    set_busy(true);
    say("Looking for stars");
    const form = new FormData();
    form.append("file", file, name);
    try {
        const response = await fetch(api, { method: "POST", body: form });
        const body = await response.json().catch(() => ({}));
        if (response.ok) show(body);
        else say(body.detail || `The server couldn't check that one (error ${response.status}).`, "bad");
    } catch {
        say("Can't reach the Stargaze server. Start it with python app.py, then open http://127.0.0.1:8001", "bad");
    } finally {
        set_busy(false);
    }
}

function show(body) {
    picture.src = body.image;
    picture.alt = body.message;
    list.replaceChildren(...body.features.map(row));
    catalog.hidden = body.features.length === 0;
    view("picture");
    say(body.message, body.found ? "good" : "");
}

function row(feature) {
    const item = document.createElement("li");
    const number = document.createElement("span");
    number.className = "number";
    number.textContent = feature.number;
    number.style.background = feature.colour;
    const kind = document.createElement("span");
    kind.className = "kind";
    kind.textContent = feature.kind;
    const where = document.createElement("span");
    where.className = "where";
    where.textContent = `${feature.width} × ${feature.height} px at ${feature.x}, ${feature.y}`;
    item.append(number, kind, where);
    return item;
}

async function open_camera() {
    if (!navigator.mediaDevices) return say("This browser can't use the camera on this page. Open http://127.0.0.1:8001 instead.", "bad");
    try {
        stream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: "environment", width: { ideal: 1920 }, height: { ideal: 1080 } },
        });
    } catch (error) {
        const blocked = error.name === "NotAllowedError";
        return say(blocked ? "Camera access is blocked. Allow it in the browser and try again." : "Couldn't find a camera to use.", "bad");
    }
    video.srcObject = stream;
    view("camera");
    camera_button.textContent = "Close camera";
    say("Point the camera at the sky, then take a photo.");
}

function close_camera() {
    stream.getTracks().forEach((track) => track.stop());
    stream = null;
    video.srcObject = null;
    view(picture.getAttribute("src") ? "picture" : "empty");
    camera_button.textContent = "Use camera";
}

function take_photo() {
    if (!video.videoWidth) return say("The camera is still starting. Try again in a second.");
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d").drawImage(video, 0, 0);
    close_camera();
    canvas.toBlob((blob) => blob && check(blob, "camera.jpg"), "image/jpeg", 0.92);
}

choose_button.addEventListener("click", () => file_input.click());
empty.addEventListener("click", () => file_input.click());
file_input.addEventListener("change", () => {
    if (file_input.files[0]) check(file_input.files[0]);
    // cleared so picking the same photo again checks it again
    file_input.value = "";
});
camera_button.addEventListener("click", () => (stream ? close_camera() : open_camera()));
capture_button.addEventListener("click", take_photo);

// a photo can also be dropped anywhere on the page
document.addEventListener("dragover", (event) => {
    event.preventDefault();
    document.body.classList.add("dropping");
});
document.addEventListener("dragleave", (event) => {
    if (!event.relatedTarget) document.body.classList.remove("dropping");
});
document.addEventListener("drop", (event) => {
    event.preventDefault();
    document.body.classList.remove("dropping");
    const file = event.dataTransfer.files[0];
    if (file) check(file);
});
