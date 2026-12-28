"use strict";
const $ = (id) => document.getElementById(id);
const all = (selector) => [...document.querySelectorAll(selector)];
const paths = {
    pen: "M4 16 16 4a2.8 2.8 0 0 1 4 4L8 20l-5 1zM14 6l4 4",
    chart: "M4 3v17h17 M9 15v-4m5 4V6m5 9V9",
    help: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M9 9a3 3 0 1 1 4 3c-1 .4-1 1-1 2m0 3h.01",
    download: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
    filter: "M3 6h18M6 12h12m-9 6h6",
    list: "M3 6h18M3 12h18M3 18h18",
    layers: "M12 3 2 8l10 5 10-5ZM2 12l10 5 10-5M2 16l10 5 10-5",
    split: "M3 4h18v16H3zM12 2v20",
    sliders: "M3 7h4m4 0h10M3 17h10m4 0h4M7 5h4v4H7zM13 15h4v4h-4z",
    brush: "M9 14c-5-2-4 5-7 6 7 2 10-1 9-4zM9 13 18 3q3-2 3 1t-9 12",
    poly: "M3 3h4v4H3zM17 6h4v4h-4zM12 17h4v4h-4zM7 5l10 3m1 2-3 7M5 7l8 10",
    bucket: "M3 12 12 3l9 9-9 9zM4 12h16M5 2l7 8m8 7q-4 5 0 5t0-5",
    erase: "M12 20H7l-5-5L14 3q1-1 2 0l5 5q1 1 0 2zM7 10l8 7m-4 3h10",
    hand: "M8 11V5a1.5 1.5 0 0 1 3 0v6-8a1.5 1.5 0 0 1 3 0v8-6a1.5 1.5 0 0 1 3 0v7-4a1.5 1.5 0 0 1 3 0v7q0 7-7 7-4 0-6-3L3 13q-1-3 2-2l3 3z",
    undo: "m8 5-5 5 5 5M3 10h11q7 0 7 8",
    redo: "m16 5 5 5-5 5m5-5H10q-7 0-7 8",
    eye: "M2 12q10-16 20 0-10 16-20 0M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
    plus: "M5 12h14M12 5v14",
    minus: "M5 12h14",
    fit: "M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6",
    left: "m15 5-7 7 7 7",
    right: "m9 5 7 7-7 7",
    crosshair: "M12 2v6m0 8v6M2 12h6m8 0h6M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0",
    lock: "M5 10h14v11H5zM8 10V7a4 4 0 1 1 8 0v3M12 15v2",
    trash: "M4 6h16M6 6l1 15h10l1-15M9 6V3h6v3M10 10v7m4-7v7",
    check: "m5 12 4 4 10-10M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0",
};
const icon = (name, size = 17) =>
    '<svg aria-hidden="true" width="' +
    size +
    '" height="' +
    size +
    '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="' +
    paths[name] +
    '"/></svg>';
all("[data-icon]").forEach((el) => {
    el.insertAdjacentHTML("afterbegin", icon(el.dataset.icon));
    if (el.title) el.setAttribute("aria-label", el.title);
});

const palette = [
    [0, "Clear sky", "#67d6a2"],
    [1, "Thick cloud", "#e1ecfc"],
    [2, "Thin cloud", "#67baff"],
    [3, "Cloud shadow", "#b497fe"],
    [99, "Uncertain", "#f4bb66"],
];
const colours = Object.fromEntries(
    palette.map(([id, , hex]) => [
        id,
        hex
            .slice(1)
            .match(/../g)
            .map((v) => parseInt(v, 16)),
    ])
);
const N = 256,
    EMPTY = 255;
const humanDate = (date) =>
    new Date(date + "T12:00:00Z").toLocaleDateString("en-GB", {
        day: "numeric",
        month: "short",
        year: "numeric",
        timeZone: "UTC",
    });
const count = (n) => n.toLocaleString("en-GB");
const percent = (n) => (n == null ? "—" : (100 * n).toFixed(1) + "%");
let session,
    index = -1,
    revision,
    done,
    labels,
    mode = "rgb",
    tool = "brush",
    label = 0;
let backwards = [],
    forwards = [],
    polygon = [],
    pointer = null,
    scale = 1,
    dx = 0,
    dy = 0,
    side = 0;
let saving = Promise.resolve(),
    pending = 0,
    failed = false,
    loading = true,
    comparing = false,
    showing = true;
const current = () => session.rows[index];
const editable = () => !loading && !failed && !session.frozen && !done;
let timeout;
function notify(message) {
    $("notice").textContent = message;
    $("notice").hidden = false;
    clearTimeout(timeout);
    timeout = setTimeout(() => ($("notice").hidden = true), 6000);
}
function ask(copy, ok = "Continue", cancel = true) {
    $("copy").innerHTML = copy;
    $("confirm").textContent = ok;
    $("cancel").hidden = !cancel;
    const dialog = $("dialog");
    dialog.showModal();
    return new Promise((resolve) => {
        dialog.onclose = () => resolve(dialog.returnValue === "ok");
        $("confirm").onclick = () => dialog.close("ok");
        $("cancel").onclick = () => dialog.close("cancel");
        dialog.oncancel = () => {
            dialog.returnValue = "cancel";
        };
    });
}
async function request(url, options = {}) {
    const response = await fetch("/api/" + url, options);
    if (!response.ok) throw Error((await response.json()).error || "Request failed");
    return response;
}
function post(path, body, headers = {}) {
    return request(path, {
        method: "POST",
        body,
        headers: { "X-Packet": session.packet, ...headers },
    }).then((r) => r.json());
}
function saveStatus() {
    $("saved").classList.toggle("error", failed);
    $("saved").innerHTML = failed
        ? "Save failed · retry"
        : pending
          ? "Saving…"
          : icon("check", 15) + "Saved locally";
    $("saved").title = failed
        ? "Click to retry. If another tab saved an edit, reload to use its version."
        : "Stored on this Mac";
}
function save(reviewed = done) {
    // Snapshot now. Queue writes so rapid strokes use consecutive server revisions.
    const mask = labels.slice(),
        id = current().id;
    pending++;
    saveStatus();
    saving = saving
        .then(async () => {
            if (failed) return;
            const state = await post("labels/" + id, mask, {
                "X-Version": String(revision),
                "X-Reviewed": reviewed ? "1" : "0",
            });
            Object.assign(session, state);
            revision = state.labels[id].version;
            done = reviewed;
            renderList();
        })
        .catch((error) => {
            failed = true;
            notify("Could not save. " + error.message);
        })
        .finally(() => {
            pending--;
            saveStatus();
            controls();
        });
    return saving;
}
$("saved").onclick = () => {
    if (failed && !pending) {
        failed = false;
        save();
    }
};
window.addEventListener("beforeunload", (e) => {
    if (pending || failed || pointer || polygon.length) {
        e.preventDefault();
        e.returnValue = true;
    }
});
const statusOf = (state) => (state.reviewed ? "done" : state.labelled ? "draft" : "todo");
const imageUrl = (id, view = mode) => "/api/image/" + id + "/" + view;
function renderList() {
    const rows = session.rows,
        filter = $("filter").value;
    const total = Object.values(session.labels).filter((s) => s.reviewed).length;
    $("count").textContent = total + " / " + rows.length;
    $("overall").style.width = (total / rows.length) * 100 + "%";
    $("overallPct").textContent = Math.round((total / rows.length) * 100) + "%";
    let site = "",
        html = "";
    rows.forEach((r, i) => {
        const state = session.labels[r.id],
            status = statusOf(state);
        if (filter !== "all" && status !== filter) return;
        if (r.site !== site) {
            site = r.site;
            html += '<div class="group">' + site + "<span>" + r.tile + "</span></div>";
        }
        const text = { todo: "Not started", draft: "In progress", done: "Reviewed" }[status];
        html +=
            '<button class="item ' +
            status +
            (i === index ? " active" : "") +
            '" data-index="' +
            i +
            '" aria-current="' +
            (i === index) +
            '">' +
            '<img alt="" loading="lazy" src="' +
            imageUrl(r.id, "rgb") +
            '"><span>' +
            humanDate(r.date) +
            "<small>" +
            text +
            "</small></span>" +
            "<i>" +
            (state.reviewed ? icon("check", 16) : "") +
            "</i></button>";
    });
    if ($("list").innerHTML !== html)
        $("list").innerHTML = html || '<p class="muted">No matching observations.</p>';
}
function revealItem() {
    const item = document.querySelector(".item.active");
    if (item) item.scrollIntoView({ block: "nearest" });
}
$("filter").onchange = () => {
    renderList();
    revealItem();
};
$("list").onclick = (e) => {
    const item = e.target.closest(".item");
    if (item) openScene(+item.dataset.index);
};
$("showList").onclick = () => {
    $("queue").classList.toggle("open");
    revealItem();
};
function step(delta, unfinished = false) {
    const rows = session.rows;
    for (let d = 1; d <= rows.length; d++) {
        const i = (index + delta * d + rows.length) % rows.length;
        const state = session.labels[rows[i].id];
        if (
            unfinished
                ? !state.reviewed
                : $("filter").value === "all" || statusOf(state) === $("filter").value
        )
            return i;
    }
    return -1;
}
$("prev").onclick = () => openScene(step(-1));
$("next").onclick = () => openScene(step(1));
async function openScene(i) {
    if (i < 0 || pointer || failed || !session || i >= session.rows.length) return;
    if (polygon.length) return notify("Finish or cancel the polygon first.");
    if (loading && index !== -1) return;
    loading = true;
    $("queue").classList.remove("open");
    try {
        await saving;
        if (failed) return;
        const r = session.rows[i];
        const response = await request("labels/" + r.id);
        const bytes = await response.arrayBuffer();
        if (bytes.byteLength !== 5 + N * N) throw Error("Invalid saved mask");
        index = i;
        revision = new DataView(bytes).getUint32(0);
        done = !!new DataView(bytes).getUint8(4);
        labels = new Uint8Array(bytes, 5);
        backwards = [];
        forwards = [];
        $("date").textContent = humanDate(r.date);
        $("place").textContent = r.site + "   ·   " + r.tile + "   ·   " + r.scene.slice(0, 3);
        $("position").textContent = index + 1 + " of " + session.rows.length;
        $("other").innerHTML = session.rows
            .filter((o) => o.site === r.site && o.id !== r.id)
            .map((o) => '<option value="' + o.id + '">' + humanDate(o.date) + "</option>")
            .join("");
        if (session.scores)
            $("other").insertAdjacentHTML(
                "afterbegin",
                '<option value="v1">V1 mask</option><option value="v2">V2 mask</option><option value="s2cloudless">s2cloudless · cloud</option>'
            );
        $("liveTag").textContent = humanDate(r.date) + " · " + (done ? "Reviewed" : "Editing");
        renderList();
        revealItem();
        setTool(done ? "pan" : "brush");
        showLabels(true);
        fit();
        render();
        displayImages();
    } catch (error) {
        notify(error.message);
    } finally {
        loading = false;
        if (labels) controls();
    }
}
let refresh = 0;
async function displayImages() {
    const id = current().id,
        token = ++refresh;
    const url = imageUrl(id);
    if ($("photo").getAttribute("src") !== url) $("photo").src = url;
    $("refMask").hidden = true;
    $("binaryKey").hidden = true;
    if (!comparing) return;
    const key = $("other").value,
        isModel = !key.startsWith("UA-");
    $("refPhoto").src = imageUrl(isModel ? id : key);
    if (isModel && session.scores) {
        try {
            const response = await request("prediction/" + key + "/" + id);
            const bytes = new Uint8Array(await response.arrayBuffer());
            if (token !== refresh) return;
            const mask = new Uint8Array(N * N);
            for (let i = 0; i < mask.length; i++) {
                const value = bytes[(Math.floor(i / N) >> 1) * (N / 2) + ((i % N) >> 1)];
                mask[i] = key === "s2cloudless" && !value ? EMPTY : value;
            }
            paint("refMask", mask);
            $("refMask").hidden = false;
            $("binaryKey").hidden = key !== "s2cloudless";
        } catch (e) {
            notify(e.message);
        }
    }
}
$("mode").onchange = () => {
    mode = $("mode").value;
    displayImages();
};
$("other").onchange = displayImages;
$("compare").onclick = () => {
    comparing = !comparing;
    $("compare").classList.toggle("active", comparing);
    $("reference").hidden = $("liveTag").hidden = !comparing;
    displayImages();
    fit();
};
$("photo").onerror = $("refPhoto").onerror = () => notify("Could not load image. Check the local server.");
$("adjust").onclick = () => {
    $("settings").hidden = !$("settings").hidden;
};
document.addEventListener("pointerdown", (e) => {
    if (!e.target.closest("#adjust,#settings")) $("settings").hidden = true;
    if (!e.target.closest("#showList,#queue")) $("queue").classList.remove("open");
});
function sliders() {
    for (const [id, out, unit] of [
        ["brightness", "exposure", "%"],
        ["contrast", "contrastText", "%"],
        ["size", "sizeText", " px"],
        ["opacity", "alphaText", "%"],
    ]) {
        const r = $(id);
        $(out).textContent = r.value + unit;
        r.style.setProperty("--pos", (100 * (r.value - r.min)) / (r.max - r.min) + "%");
    }
    $("stage").style.setProperty(
        "--filter",
        "brightness(" + $("brightness").value + "%) contrast(" + $("contrast").value + "%)"
    );
    $("stage").style.setProperty("--alpha", $("opacity").value / 100);
    cursorSize();
}
all("input[type=range]").forEach((r) => (r.oninput = sliders));
$("reset").onclick = () => {
    $("brightness").value = 154;
    $("contrast").value = 114;
    sliders();
};
function cursorSize() {
    $("cursor").style.width = $("cursor").style.height = Math.max(3, ($("size").value * side) / N) + "px";
}
function layout() {
    const w = $("primary").clientWidth,
        h = $("primary").clientHeight;
    const top = comparing ? 110 : 72;
    const base = Math.min(w - 22, h - top - 64);
    side = Math.max(70, base) * scale;
    const cx = w / 2,
        cy = (h + top - 64) / 2;
    const clamp = (v, b) => Math.max(-b, Math.min(b, v));
    dx = clamp(dx, Math.max(0, (side - w) / 2));
    dy = clamp(dy, Math.max(0, (side - h + top + 64) / 2));
    for (const sheet of [$("sheet"), $("refSheet")]) {
        sheet.style.width = sheet.style.height = side + "px";
        sheet.style.left = cx - side / 2 + dx + "px";
        sheet.style.top = cy - side / 2 + dy + "px";
    }
    $("level").textContent = Math.round(scale * 100) + "%";
    const metres = [1000, 500, 200, 100, 50, 20, 10].find((m) => (m * side) / 2560 < 100) || 10;
    $("scale").style.width = (metres * side) / 2560 + "px";
    $("scale").innerHTML = "<span>" + (metres === 1000 ? "1 km" : metres + " m") + "</span>";
    cursorSize();
}
function fit() {
    scale = 1;
    dx = dy = 0;
    layout();
}
function zoom(factor, event) {
    const next = Math.max(1, Math.min(16, scale * factor));
    if (event) {
        const box = event.currentTarget.getBoundingClientRect();
        const x = event.clientX - box.left - box.width / 2,
            y = event.clientY - box.top - box.height / 2 - (comparing ? 23 : 4);
        dx = x - ((x - dx) * next) / scale;
        dy = y - ((y - dy) * next) / scale;
    }
    scale = next;
    layout();
}
$("in").onclick = () => zoom(1.5);
$("out").onclick = () => zoom(1 / 1.5);
$("fit").onclick = fit;
new ResizeObserver(layout).observe($("primary"));

// A brush stroke, polygon or fill is one undo step. Empty and uncertain never share a code.
$("classes").innerHTML = palette
    .map(
        ([id, name, colour], i) =>
            '<button data-class="' +
            id +
            '" style="--class:' +
            colour +
            '"><i class="swatch"></i>' +
            name +
            '<span class="stat" id="stat' +
            id +
            '"></span><kbd>' +
            (i + 1) +
            "</kbd></button>"
    )
    .join("");
function choose(id) {
    if (polygon.length || pointer) return;
    label = id;
    all("[data-class]").forEach((b) => {
        b.classList.toggle("active", +b.dataset.class === label);
        b.setAttribute("aria-pressed", +b.dataset.class === label);
    });
    if (tool === "erase" || tool === "pan") setTool("brush");
    showLabels(true);
}
all("[data-class]").forEach((b) => (b.onclick = () => choose(+b.dataset.class)));
function setTool(name) {
    if (pointer) return;
    if (polygon.length) return notify("Finish or cancel the polygon first.");
    tool = name;
    all("[data-tool]").forEach((b) => {
        b.classList.toggle("active", b.dataset.tool === tool);
        b.setAttribute("aria-pressed", b.dataset.tool === tool);
    });
    $("primary").style.cursor = tool === "pan" ? "grab" : "crosshair";
    $("cursor").style.display = "none";
}
all("[data-tool]").forEach((b) => (b.onclick = () => setTool(b.dataset.tool)));
function showLabels(on) {
    showing = on;
    $("stage").classList.toggle("peek", !on);
    $("eye").classList.toggle("active", !on);
}
$("eye").onclick = () => showLabels(!showing);
function paint(id, mask) {
    const ctx = $(id).getContext("2d"),
        im = ctx.createImageData(N, N);
    for (let i = 0; i < mask.length; i++) {
        const c = colours[mask[i]];
        if (c) {
            im.data[i * 4] = c[0];
            im.data[i * 4 + 1] = c[1];
            im.data[i * 4 + 2] = c[2];
            im.data[i * 4 + 3] = 255;
        }
    }
    ctx.putImageData(im, 0, 0);
}
function render() {
    paint("mask", labels);
    const totals = new Uint32Array(256);
    for (const id of labels) totals[id]++;
    $("distribution").innerHTML = palette
        .map(([id, , hex]) => {
            const area = totals[id] / labels.length;
            $("stat" + id).textContent = area ? percent(area) : "";
            return '<i style="width:' + area * 100 + "%;background:" + hex + '"></i>';
        })
        .join("");
    $("percent").textContent = totals[EMPTY]
        ? Math.floor(100 - (100 * totals[EMPTY]) / labels.length) + "%"
        : "100%";
    $("remaining").textContent = count(totals[EMPTY]) + " unlabelled · " + count(totals[99]) + " uncertain";
    controls();
}
function controls() {
    if (!labels) return;
    $("liveTag").textContent = humanDate(current().date) + " · " + (done ? "Reviewed" : "Editing");
    const disabled = !editable(),
        complete = !labels.includes(EMPTY);
    $("undo").disabled = disabled || !backwards.length;
    $("redo").disabled = disabled || !forwards.length;
    $("remainder").disabled = disabled || complete;
    $("clear").disabled = disabled || labels.every((v) => v === EMPTY);
    $("review").disabled = failed || loading || pending > 0 || !complete || !!polygon.length;
    $("review").textContent = session.frozen
        ? "View benchmark"
        : done
          ? "Reopen for editing"
          : "Mark reviewed & next";
    $("status").textContent = done ? "Reviewed" : "Labelled";
    $("blind").innerHTML = icon("lock", 13) + (session.frozen ? "Locked" : "Blind review");
    all("[data-tool]").forEach((b) => (b.disabled = disabled && b.dataset.tool !== "pan"));
    all("[data-class]").forEach((b) => (b.disabled = disabled));
    $("size").disabled = disabled;
}
function commit(before) {
    if (labels.every((v, i) => v === before[i])) return;
    backwards.push(before);
    if (backwards.length > 40) backwards.shift();
    forwards = [];
    render();
    save();
}
function historyStep(from, to) {
    if (!editable() || pointer || !from.length || polygon.length) return;
    to.push(labels);
    labels = from.pop();
    showLabels(true);
    render();
    save();
}
$("undo").onclick = () => historyStep(backwards, forwards);
$("redo").onclick = () => historyStep(forwards, backwards);
$("remainder").onclick = () => {
    if (!editable() || pointer || polygon.length) return;
    const before = labels.slice();
    for (let i = 0; i < labels.length; i++) if (labels[i] === EMPTY) labels[i] = label;
    showLabels(true);
    commit(before);
};
$("clear").onclick = async () => {
    if (!editable() || pointer || polygon.length) return;
    if (
        await ask(
            "<h2>Clear this observation?</h2><p>All pixels on this date will become unlabelled. You can undo this while the image is open.</p>",
            "Clear labels"
        )
    ) {
        const old = labels.slice();
        labels.fill(EMPTY);
        commit(old);
    }
};
$("review").onclick = async () => {
    if (session.frozen) return showReport();
    if (pending || pointer || loading || failed || polygon.length || labels.includes(EMPTY)) return;
    loading = true;
    controls();
    const wasDone = done;
    await save(!done);
    loading = false;
    controls();
    if (failed) return;
    if (wasDone) {
        setTool("brush");
        $("liveTag").textContent = humanDate(current().date) + " · Editing";
        backwards = [];
        forwards = [];
        controls();
        return;
    }
    const next = step(1, true);
    if (next < 0) {
        setTool("pan");
        showReport();
    } else {
        $("filter").value = "all";
        openScene(next);
    }
};
function point(e) {
    const box = $("sheet").getBoundingClientRect();
    return [((e.clientX - box.left) * N) / box.width, ((e.clientY - box.top) * N) / box.height];
}
const inside = ([x, y]) => x >= 0 && y >= 0 && x < N && y < N;
function dot(x, y) {
    const rad = +$("size").value / 2;
    // Centre even diameters on a cell boundary and odd ones on a pixel centre.
    const cx = Math.round(x - rad) + rad - 0.5,
        cy = Math.round(y - rad) + rad - 0.5;
    for (let r = Math.max(0, Math.ceil(cy - rad)); r <= Math.min(N - 1, cy + rad); r++)
        for (let c = Math.max(0, Math.ceil(cx - rad)); c <= Math.min(N - 1, cx + rad); c++)
            if ((r - cy) ** 2 + (c - cx) ** 2 <= rad * rad)
                labels[r * N + c] = tool === "erase" ? EMPTY : label;
}
function flood([x, y]) {
    const start = Math.floor(y) * N + Math.floor(x),
        from = labels[start];
    if (from === label) return;
    const queue = [start];
    function visit(i) {
        if (labels[i] === from) {
            labels[i] = label;
            queue.push(i);
        }
    }
    labels[start] = label;
    while (queue.length) {
        const i = queue.pop();
        if (i % N) visit(i - 1);
        if (i % N !== N - 1) visit(i + 1);
        if (i >= N) visit(i - N);
        if (i + N < N * N) visit(i + N);
    }
}
function drawPolygon(hover) {
    const ctx = $("outline").getContext("2d");
    ctx.clearRect(0, 0, N, N);
    $("polyHelp").hidden = !polygon.length;
    $("finish").disabled = polygon.length < 3;
    if (!polygon.length) return;
    ctx.beginPath();
    ctx.moveTo(...polygon[0]);
    for (const p of polygon.slice(1)) ctx.lineTo(...p);
    if (hover) ctx.lineTo(...hover);
    ctx.strokeStyle = "#fff";
    ctx.lineWidth = Math.max(0.45, (N * 1.7) / side);
    ctx.stroke();
    ctx.fillStyle = "#fff";
    for (const p of polygon) {
        ctx.beginPath();
        ctx.arc(...p, Math.max(0.8, (N * 3) / side), 0, Math.PI * 2);
        ctx.fill();
    }
}
function endPolygon(apply) {
    if (apply && polygon.length >= 3 && editable()) {
        const before = labels.slice(),
            path = new Path2D(),
            ctx = $("outline").getContext("2d");
        path.moveTo(...polygon[0]);
        for (const p of polygon.slice(1)) path.lineTo(...p);
        path.closePath();
        for (let i = 0; i < labels.length; i++)
            if (ctx.isPointInPath(path, (i % N) + 0.5, Math.floor(i / N) + 0.5)) labels[i] = label;
        commit(before);
    }
    polygon = [];
    drawPolygon();
    controls();
}
$("finish").onclick = () => endPolygon(true);
$("cancelPoly").onclick = () => endPolygon(false);
function stroke(e) {
    if (!pointer || pointer.id !== e.pointerId) return;
    if (pointer.pan) {
        dx = pointer.dx + e.clientX - pointer.x;
        dy = pointer.dy + e.clientY - pointer.y;
        layout();
        return;
    }
    const [x, y] = point(e),
        [a, b] = pointer.last;
    const steps = Math.max(1, Math.ceil(Math.hypot(x - a, y - b) / Math.max(0.5, $("size").value / 4)));
    for (let i = 1; i <= steps; i++) dot(a + ((x - a) * i) / steps, b + ((y - b) * i) / steps);
    pointer.last = [x, y];
    paint("mask", labels);
}
for (const pane of all(".pane")) {
    pane.addEventListener(
        "wheel",
        (e) => {
            e.preventDefault();
            if (!pointer) zoom(Math.exp(-e.deltaY * 0.002), e);
        },
        { passive: false }
    );
    pane.onpointerdown = (e) => {
        if (pointer || loading || !labels || e.target.closest("select,label") || e.button > 1) return;
        const pan = tool === "pan" || e.button === 1 || pane.id === "reference" || !editable();
        const p = point(e);
        if (!pan && !inside(p)) return;
        if (!pan) {
            if (!$("photo").complete || !$("photo").naturalWidth)
                return notify("Wait for the image to load.");
            showLabels(true);
            if (tool === "poly") {
                if (
                    polygon.length >= 3 &&
                    (Math.hypot(p[0] - polygon[0][0], p[1] - polygon[0][1]) * side) / N < 8
                )
                    endPolygon(true);
                else {
                    polygon.push(p);
                    drawPolygon();
                    controls();
                }
                return;
            }
            if (tool === "fill") {
                const old = labels.slice();
                flood(p);
                commit(old);
                return;
            }
        }
        pane.setPointerCapture(e.pointerId);
        pointer = {
            id: e.pointerId,
            pan,
            dx,
            dy,
            x: e.clientX,
            y: e.clientY,
            last: p,
            before: pan ? null : labels.slice(),
        };
        stroke(e);
    };
    pane.onpointermove = (e) => {
        stroke(e);
        if (pane.id !== "primary") return;
        const p = point(e);
        $("coords").innerHTML =
            icon("crosshair", 15) +
            (inside(p) ? "X " + Math.floor(p[0]) + "   Y " + Math.floor(p[1]) : "256 × 256 px");
        if (polygon.length) drawPolygon(p);
        const cursor = $("cursor"),
            box = pane.getBoundingClientRect();
        cursor.style.display =
            inside(p) && editable() && ["brush", "erase"].includes(tool) ? "block" : "none";
        cursor.style.left = e.clientX - box.left + "px";
        cursor.style.top = e.clientY - box.top + "px";
    };
    pane.onpointerleave = () => {
        $("cursor").style.display = "none";
    };
    pane.onpointerup =
        pane.onpointercancel =
        pane.onlostpointercapture =
            (e) => {
                if (pointer?.id !== e.pointerId) return;
                const old = pointer.before;
                if (e.type === "pointerup") stroke(e);
                pointer = null;
                if (old) commit(old);
            };
}
function navigate(report) {
    $("report").hidden = !report;
    $("workspace").hidden = report;
    $("annotate").classList.toggle("active", !report);
    $("benchmark").classList.toggle("active", report);
    $("queue").classList.remove("open");
}
function scoreTable(items) {
    return (
        "<table><thead><tr><th>Model</th><th>Precision</th><th>Recall</th><th>F1</th><th>IoU</th><th>Reference pixels</th></tr></thead><tbody>" +
        items
            .map(
                ([model, m]) =>
                    '<tr><th scope="row">' +
                    model +
                    "</th>" +
                    ["precision", "recall", "f1", "iou"]
                        .map((k) => "<td>" + percent(m[k]) + "</td>")
                        .join("") +
                    "<td>" +
                    count(m.support) +
                    "</td></tr>"
            )
            .join("") +
        "</tbody></table>"
    );
}
function resultsView(scores) {
    const m = scores.models;
    let html =
        "<h1>Benchmark results</h1><p>Locked human labels · " +
        scores.locations +
        " locations · " +
        scores.observations +
        " observations · " +
        count(scores.scored) +
        " scored pixels · " +
        count(scores.uncertain) +
        " uncertain</p>" +
        '<div class="block"><h2>Cloud detection</h2><p>Thick and thin cloud count as cloud. Clear sky and shadow count as non-cloud for all three models.</p>' +
        scoreTable([
            ["s2cloudless", m.s2cloudless.cloud],
            ["V1", m.v1.cloud],
            ["V2", m.v2.cloud],
        ]) +
        "</div>" +
        "<p>Clear pixels rejected as cloud or shadow · V1 " +
        percent(m.v1.clear_rejected) +
        " · V2 " +
        percent(m.v2.clear_rejected) +
        "</p>";
    for (const [id, title] of palette.slice(0, 4)) {
        const k = scores.classes[id];
        html +=
            '<div class="block"><h2>' +
            title +
            "</h2>" +
            scoreTable([
                ["V1", m.v1.classes[k]],
                ["V2", m.v2.classes[k]],
            ]) +
            "</div>";
    }
    return (
        html +
        "<p>A dash means there was no denominator. Repeated observations and neighbouring pixels are correlated. Use Compare to inspect model masks. Export labels includes the scores and per-observation CSV.</p>"
    );
}
async function showReport() {
    if (!session || pointer || loading || failed) return;
    if (polygon.length) return notify("Finish or cancel your polygon first.");
    await saving;
    if (failed) return;
    navigate(true);
    const list = Object.values(session.labels),
        n = list.filter((a) => a.reviewed).length,
        locked = session.frozen;
    let total = list.reduce((v, a) => v + a.labelled - a.uncertain, 0);
    if (session.scores) {
        $("report").innerHTML = resultsView(session.scores);
        return;
    }
    $("report").innerHTML =
        "<h1>Model benchmark</h1><p>V1, V2 and s2cloudless · Ukrainian Sentinel-2 imagery</p>" +
        '<div class="block"><h2>' +
        n +
        " of " +
        list.length +
        ' observations reviewed</h2><div class="progress"><i style="width:' +
        (n / list.length) * 100 +
        '%"></i></div>' +
        "<p>" +
        count(total) +
        " labelled pixels eligible for scoring. Uncertain pixels are excluded.</p>" +
        "<p>" +
        (locked
            ? "Labels are locked. Run the benchmark to view the results."
            : "Predictions stay hidden until you have reviewed and locked the whole set. You can revisit any observation before locking.") +
        "</p>" +
        '<button class="primary" id="run">' +
        (locked ? "Run benchmark" : n === list.length ? "Lock labels & benchmark" : "Continue review") +
        "</button></div>" +
        "<h2>How the comparison works</h2><p>We compare thick and thin cloud together against the cloud-only detector at its fixed 0.4 threshold. V1 and V2 also get separate scores for clear sky, thick cloud, thin cloud and shadow. Each 20 m prediction covers four manually labelled 10 m pixels.</p>";
    $("run").onclick = async () => {
        if (n < list.length) {
            $("filter").value = "all";
            navigate(false);
            await openScene(step(1, true));
            return;
        }
        if (!locked) {
            if (!total) return notify("Every pixel is uncertain. Reopen a scene to check your labels.");
            const ok = await ask(
                "<h2>Lock all human labels?</h2><p>This ends the blind review. You cannot edit this set after seeing the predictions. Export a copy first if you need a separate record.</p><p>All reviewed masks will be frozen together and scored locally.</p>",
                "Lock & benchmark"
            );
            if (!ok) return;
        }
        const btn = $("run");
        btn.disabled = true;
        btn.textContent = "Scoring…";
        try {
            if (!locked) session.frozen = (await post("lock", session.digest)).frozen;
            session.scores = await post("benchmark", "");
            location.reload();
        } catch (e) {
            notify(e.message);
            await showReport();
        }
    };
}
$("benchmark").onclick = showReport;
$("annotate").onclick = () => {
    navigate(false);
    layout();
    revealItem();
};
$("export").onclick = async () => {
    await saving;
    if (failed || pointer || polygon.length) return notify("Finish and save your changes first.");
    location.href = "/api/export";
};
$("help").onclick = () =>
    ask(
        "<h2>Review a Sentinel-2 observation</h2>" +
            "<p>Compare the same location on another date. The left image is editable. Change the spectral view or adjust brightness to inspect edges. Infrared makes vegetation stand out.</p>" +
            "<p><b>Clear sky</b> includes unobscured ground, water and dark forest. <b>Thick cloud</b> hides the surface. Through <b>thin cloud</b> some surface detail remains. <b>Cloud shadow</b> is ground darkened by cloud. Use <b>uncertain</b> for ambiguous pixels.</p>" +
            "<p>Choose a class with 1–5. Paint with B, erase with E, or use P and click corners, then Enter. Esc cancels. F fills a connected area of the same label. H pans. Scroll to zoom and press 0 to fit. V toggles the overlay. Undo with ⌘/Ctrl Z.</p>" +
            "<p>Draw exceptions first, then fill all remaining unlabelled pixels with the selected class. Check the entire image and mark it reviewed. Each edit saves locally. Reopen a reviewed image to correct it before locking the set.</p>",
        "Got it",
        false
    );
document.addEventListener("keydown", (e) => {
    if (
        $("dialog").open ||
        !session ||
        loading ||
        pointer ||
        !$("report").hidden ||
        e.target.matches("select,input")
    )
        return;
    const key = e.key.toLowerCase();
    if (e.metaKey || e.ctrlKey) {
        if (key === "z") {
            e.preventDefault();
            $(e.shiftKey ? "redo" : "undo").click();
        }
        return;
    }
    const tools = { b: "brush", p: "poly", h: "pan", e: "erase", f: "fill" };
    if (tools[key]) document.querySelector('[data-tool="' + tools[key] + '"]').click();
    if (/^[1-5]$/.test(key) && editable()) choose(palette[+key - 1][0]);
    if (key === "escape") {
        endPolygon(false);
        $("settings").hidden = true;
    }
    if (key === "enter" && polygon.length) {
        e.preventDefault();
        $("finish").click();
    }
    if (key === "[") $("size").stepDown();
    if (key === "]") $("size").stepUp();
    if (key === "[" || key === "]") sliders();
    const actions = {
        v: "eye",
        "?": "help",
        0: "fit",
        "-": "out",
        "=": "in",
        "+": "in",
        arrowleft: "prev",
        arrowright: "next",
    };
    if (actions[key]) {
        e.preventDefault();
        $(actions[key]).click();
    }
});
async function init() {
    session = await (await request("session")).json();
    if (session.size !== N) throw Error("Image size differs from the annotation grid");
    choose(0);
    sliders();
    const i = session.rows.findIndex((r) => !session.labels[r.id].reviewed);
    await openScene(Math.max(i, 0));
    saveStatus();
    if (session.frozen) showReport();
}
init().catch((e) => {
    $("date").textContent = "Unable to open packet";
    notify(e.message);
});
