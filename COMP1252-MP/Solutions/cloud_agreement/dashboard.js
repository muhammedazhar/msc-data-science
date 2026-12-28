"use strict";

const $ = (selector) => document.querySelector(selector);
const all = (selector) => [...document.querySelectorAll(selector)];
const read = (id) => JSON.parse($("#" + id).textContent);
const data = read("report");
const records = data.records;
const size = data.size;
const names = ["Clear sky", "Thick cloud", "Thin cloud", "Shadow"];
const colours = ["#67d6a2", "#e1ecfc", "#67baff", "#b497fe"];
const demoBackdrop = "#364234",
    coral = "#ff937b",
    gold = "#f4bb66";
const number = (n) => n.toLocaleString("en-GB");
const percent = (n) => (n === null ? "—" : (n * 100).toFixed(2) + "%");
const key = (i, j) => String(i) + "-" + j;
const title = (r) => r.site + " · " + r.date;
const swatch = (colour) => '<i class="swatch" style="background:' + colour + '"></i>';
const label = (i) => swatch(colours[i]) + names[i];
const heading = (cols) =>
    "<thead><tr>" + cols.map((c) => "<th scope='col'>" + c + "</th>").join("") + "</tr></thead>";
const table = (cols, rows) => "<table>" + heading(cols) + "<tbody>" + rows.join("") + "</tbody></table>";
let unit = window.matchMedia("(max-width: 480px)").matches ? "rate" : "count";
let selected = 0;
let ranking = [];

function setup() {
    const demo = data.demo;
    $("#badge").textContent = demo ? "Synthetic demo" : "Locked review";
    $("#badge").classList.toggle("demo", demo);
    if (demo) document.title = "Synthetic demo · " + document.title;
    $("#context").textContent = demo
        ? "Fictional masks for testing. No human or satellite annotations are shown."
        : records.length +
          " observations · " +
          Object.keys(data.sites).length +
          " locations · Sentinel-2 at 10 m";
    $("#source").textContent = demo
        ? "Synthetic example · No research results"
        : "Contains modified Copernicus Sentinel data 2018 and 2019.";
    $("#explain").textContent = demo
        ? "All counts and maps in this preview come from synthetic examples."
        : "These two frozen sets of labels cover the same 10 m pixels. They were compared after the human review was locked.";
    $("#layers").hidden = demo;
    $("#guide").onclick = () => $("#help").showModal();
    $("#export").onclick = () => $("#download").showModal();
    $("#csv").onclick = () => save("csv", read("table-data"), "text/csv");
    $("#json").onclick = () => save("json", JSON.stringify(data, null, 2), "application/json");
    for (const id of ["scope", "location"]) {
        const list = $("#" + id);
        list.add(new Option("All locations", ""));
        for (const site of Object.keys(data.sites)) list.add(new Option(site, site));
    }
    $("#scope").onchange = () => {
        $("#location").value = $("#scope").value;
        ranking = [];
        summary();
    };
    for (const b of all("[data-unit]"))
        b.onclick = () => {
            unit = b.dataset.unit;
            summary();
        };
    for (const b of all("[data-tab]")) b.onclick = () => tab(b.dataset.tab);
    for (const [value, text] of [
        ["diff", "All differences"],
        ["excluded", "Uncertain on either side"],
        ["match", "All matches"],
    ]) {
        $("#pair").add(new Option(text, value));
    }
    names.forEach((a, i) =>
        names.forEach((b, j) => {
            $("#pair").add(new Option(a + " → " + b, key(i, j)));
        })
    );
    for (const id of ["order", "pair"]) $("#" + id).onchange = rank;
    $("#location").onchange = () => {
        $("#scope").value = $("#location").value;
        summary();
        rank();
    };
    $("#reset").onclick = () => inspect("diff", "");
    $("#prev").onclick = () => choose(selected - 1);
    $("#next").onclick = () => choose(selected + 1);
    $("#mode").onchange = setImagery;
    $("#opacity").oninput = () => $(".frames").style.setProperty("--opacity", $("#opacity").value / 100);
    if (!demo) $("#opacity").oninput();
    setupMaps();
    summary();
}

function save(ext, text, type) {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([text], { type }));
    link.download = (data.demo ? "demo-" : "") + "agreement." + ext;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

function tab(which) {
    for (const b of all("[data-tab]")) {
        const active = b.dataset.tab === which;
        b.setAttribute("aria-pressed", String(active));
        $("#" + b.dataset.tab).hidden = !active;
    }
    $("#scopeLabel").hidden = which !== "overview";
    if (which === "inspector" && !ranking.length) rank();
}

function inspect(pair, site = $("#scope").value) {
    if ($("#scope").value !== site) {
        $("#scope").value = site;
        summary();
    }
    $("#location").value = site;
    $("#pair").value = pair;
    $("#order").value = "count";
    rank();
    tab("inspector");
    window.scrollTo(0, 0);
    $("#pair").focus({ preventScroll: true });
}

function summary() {
    const site = $("#scope").value;
    const r = site ? data.sites[site] : data.pooled;
    const subset = records.filter((row) => !site || row.site === site);
    const items = [
        ["Four-class agreement", percent(r.agreement), number(r.matches) + " exact matches"],
        ["Cloud vs non-cloud", percent(r.cloud_agreement), "Binary agreement"],
        ["Cohen’s κ", r.kappa === null ? "—" : r.kappa.toFixed(3), "Adjusted for chance"],
        ["Disagreements", number(r.disagreed), "Of " + number(r.scored) + " shared pixels"],
    ];
    $("#indicators").innerHTML = items
        .map(
            ([a, b, c]) =>
                '<div class="indicator"><span>' +
                a +
                "</span><strong>" +
                b +
                "</strong><small>" +
                c +
                "</small></div>"
        )
        .join("");
    for (const b of all("[data-unit]")) b.setAttribute("aria-pressed", String(b.dataset.unit === unit));
    const patterns = [];
    const rows = r.matrix.map((row, i) => {
        const count = r.classes[data.classes[i]].human;
        const cells = row.map((n, j) => {
            if (i !== j && n > 0) patterns.push({ i, j, n });
            const rate = count === 0 ? null : n / count;
            const strength = Math.sqrt(rate || 0);
            const fill = i === j ? "var(--accent)" : "var(--diff)";
            const text = unit === "count" ? number(n) : percent(rate);
            const hint =
                "Human " +
                names[i] +
                ", AI " +
                names[j] +
                ", " +
                number(n) +
                " pixels, " +
                percent(rate) +
                " of row";
            return (
                '<td><button data-pair="' +
                key(i, j) +
                '" title="' +
                hint +
                '" aria-label="' +
                hint +
                '" ' +
                (n
                    ? `style="background:color-mix(in srgb, ${fill} ${8 + 24 * strength}%, var(--panel))"`
                    : "disabled") +
                ">" +
                text +
                "</button></td>"
            );
        });
        return '<tr><th scope="row">' + label(i) + "</th>" + cells.join("") + "</tr>";
    });
    $("#matrix").dataset.unit = unit;
    $("#matrix").innerHTML = table(["Human ↓ · AI →", ...names], rows);
    patterns.sort((a, b) => b.n - a.n);
    $("#patterns").innerHTML =
        patterns
            .slice(0, 4)
            .map(({ i, j, n }) => {
                const affected = subset.filter((item) => item.matrix[i][j] > 0).length;
                return (
                    '<button class="pattern" data-pair="' +
                    key(i, j) +
                    '"><span class="row"><span>' +
                    label(i) +
                    " → " +
                    label(j) +
                    "</span><span>" +
                    number(n) +
                    "</span></span>" +
                    '<span class="track"><i style="width:' +
                    (100 * n) / patterns[0].n +
                    '%"></i></span>' +
                    "<small>" +
                    percent(n / r.disagreed) +
                    " of differences · " +
                    affected +
                    " of " +
                    subset.length +
                    " observations</small></button>"
                );
            })
            .join("") || (r.scored ? "All shared labels agree." : "No pixels have two definite labels.");
    $("#patternNote").textContent = patterns.length ? "Select a pattern to see where it occurs." : "";
    for (const b of all("[data-pair]")) b.onclick = () => inspect(b.dataset.pair);
    const metrics = data.classes.map((name, i) => {
        const c = r.classes[name],
            change = c.ai - c.human;
        const values = [
            number(c.human),
            number(c.ai),
            ...[c.precision, c.recall, c.f1, c.iou].map(percent),
            (change > 0 ? "+" : "") + number(change),
        ];
        return (
            '<tr><th scope="row">' +
            label(i) +
            "</th>" +
            values.map((v) => "<td>" + v + "</td>").join("") +
            "</tr>"
        );
    });
    $("#classTable").innerHTML = table(
        ["Class", "Human", "AI", "Precision", "Recall", "F1", "IoU", "Net change"],
        metrics
    );
    const coverage = [
        ["Shared", r.scored, colours[0]],
        ["Human uncertain only", r.human_only_uncertain, gold],
        ["AI uncertain only", r.ai_only_uncertain, colours[2]],
        ["Both uncertain", r.both_uncertain, colours[3]],
    ];
    $("#coverageNote").textContent =
        number(r.total - r.scored) +
        " of " +
        number(r.total) +
        " excluded (" +
        percent(1 - r.scored / r.total) +
        ")";
    $("#coverageBar").innerHTML = coverage
        .map(([, n, c]) => '<span style="flex:' + n + ";background:" + c + '"></span>')
        .join("");
    $("#coverage").innerHTML = coverage
        .map(([name, n, c]) => "<span>" + swatch(c) + name + " <b>" + number(n) + "</b></span>")
        .join("");
}

function highlightCount(r, filter) {
    if (filter === "diff") return r.disagreed;
    if (filter === "match") return r.matches;
    if (filter === "excluded") return r.total - r.scored;
    const [i, j] = filter.split("-").map(Number);
    return r.matrix[i][j];
}

function rank() {
    const filter = $("#pair").value,
        site = $("#location").value;
    const sort = $("#order").value;
    ranking = records
        .map((r, i) => ({ r, i, n: highlightCount(r, filter) }))
        .filter(({ r, n }) => (!site || site === r.site) && (filter === "diff" || n > 0));
    ranking.sort((a, b) => {
        if (sort === "date") return a.r.date.localeCompare(b.r.date);
        if (sort === "rate") return (a.r.agreement ?? 2) - (b.r.agreement ?? 2);
        return b.n - a.n;
    });
    $("#empty").hidden = ranking.length > 0;
    $("#inspection").hidden = !ranking.length;
    if (!ranking.length) return;
    $("#matches").textContent =
        ranking.length +
        (ranking.length === 1 ? " observation · " : " observations · ") +
        number(ranking.reduce((s, item) => s + item.n, 0)) +
        " highlighted pixels";
    const rows = ranking.map(({ r, n }, i) => {
        const values = [
            number(n),
            percent(r.agreement),
            number(r.disagreed),
            number(r.scored),
            number(r.total - r.scored),
        ];
        return (
            '<tr><th scope="row"><button data-index="' +
            i +
            '"></button></th>' +
            values.map((v) => "<td>" + v + "</td>").join("") +
            "</tr>"
        );
    });
    $("#observations").innerHTML = table(
        ["Observation", "Highlighted", "Agreement", "Differences", "Shared", "Excluded"],
        rows
    );
    all("[data-index]").forEach((button, i) => {
        button.textContent = title(ranking[i].r);
        button.onclick = () => {
            choose(i);
            $("#inspector").scrollIntoView({ block: "start" });
            $("#next").disabled
                ? $("#prev").focus({ preventScroll: true })
                : $("#next").focus({ preventScroll: true });
        };
    });
    choose(0);
}

const maps = all(".view");
const point = { x: 128, y: 128 };
let zoom = 1,
    left = 0,
    topEdge = 0;
let pair, human, ai;

function setImagery() {
    if (data.demo) return;
    for (const img of all(".view img")) img.src = "data:image/png;base64," + pair[$("#mode").value];
}

function drawMap(view, colourAt) {
    const context = view.querySelector("canvas").getContext("2d");
    const image = context.createImageData(size, size);
    const rgb = {};
    for (const hex of [...colours, gold, coral, demoBackdrop]) {
        const value = Number.parseInt(hex.slice(1), 16);
        rgb[hex] = [value >> 16, (value >> 8) & 255, value & 255, 255];
    }
    for (let i = 0; i < human.length; i++) {
        const colour = colourAt(i);
        if (colour) image.data.set(rgb[colour], i * 4);
    }
    context.putImageData(image, 0, 0);
}

function choose(index) {
    selected = index;
    const { r, i, n } = ranking[index];
    const filter = $("#pair").value;
    const [from, to] = filter.split("-").map(Number);
    pair = read("pair-" + i);
    const decode = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
    human = decode(pair.human);
    ai = decode(pair.ai);
    $("#scene").textContent = title(r);
    $("#sceneStats").textContent =
        number(n) +
        " highlighted · " +
        percent(r.agreement) +
        " agreement · " +
        number(r.scored) +
        " shared pixels";
    $("#position").textContent = index + 1 + " / " + ranking.length;
    $("#prev").disabled = index === 0;
    $("#next").disabled = index === ranking.length - 1;
    $("#focusTitle").textContent = $("#pair").selectedOptions[0].text;
    all("#observations tbody tr").forEach((row, k) =>
        row.setAttribute("aria-current", String(k === index))
    );
    const active = $("#observations tr[aria-current=true]");
    const container = $("#observations");
    const rowTop = active.getBoundingClientRect().top - container.getBoundingClientRect().top;
    if (rowTop < 44 || rowTop + active.offsetHeight > container.clientHeight) {
        container.scrollTop += rowTop - 48;
    }
    setImagery();
    drawMap(maps[0], (k) => colours[human[k]] || gold);
    drawMap(maps[1], (k) => colours[ai[k]] || gold);
    drawMap(maps[2], (k) => {
        const h = human[k],
            a = ai[k];
        if (h === 99 || a === 99) return gold;
        const focus = filter === "diff" ? h !== a : filter === "match" ? h === a : h === from && a === to;
        if (focus) return coral;
        return data.demo ? demoBackdrop : null;
    });
    const legend = names.map((name, j) => swatch(colours[j]) + name);
    legend.push(swatch(gold) + "Uncertain", swatch(coral) + "Highlighted");
    if (filter === "excluded") legend.pop();
    $("#legend").innerHTML = legend.map((s) => "<span>" + s + "</span>").join("");
    point.x = point.y = size / 2;
    setZoom(1);
}

function setZoom(value) {
    zoom = Math.max(1, Math.min(8, value));
    const origin = (c) => Math.max(0, Math.min(size - size / zoom, c + 0.5 - size / (2 * zoom)));
    left = origin(point.x);
    topEdge = origin(point.y);
    const style = $(".frames").style;
    style.setProperty("--zoom", zoom);
    style.setProperty("--dx", (-100 * left * zoom) / size + "%");
    style.setProperty("--dy", (-100 * topEdge * zoom) / size + "%");
    $("#fit").textContent = zoom === 1 ? "Fit" : zoom + "× · Fit";
    $("#minus").disabled = zoom === 1;
    $("#plus").disabled = zoom === 8;
    probe();
}

function probe() {
    const index = point.y * size + point.x;
    const x = ((point.x + 0.5 - left) * zoom) / size;
    const y = ((point.y + 0.5 - topEdge) * zoom) / size;
    for (const marker of all(".view i")) {
        marker.style.left = 100 * x + "%";
        marker.style.top = 100 * y + "%";
    }
    const desc = (code) => names[code] || "Uncertain";
    $("#probe").textContent =
        "(" + point.x + ", " + point.y + ")  " + desc(human[index]) + " → " + desc(ai[index]);
}

function setupMaps() {
    const clamp = (x) => Math.max(0, Math.min(size - 1, Math.floor(x)));
    maps.forEach((view) => {
        const name = view.previousElementSibling.textContent;
        view.tabIndex = 0;
        view.setAttribute("role", "button");
        view.setAttribute("aria-label", name + ". Zoom linked maps");
        view.setAttribute("aria-describedby", "instruction probe");
        view.innerHTML =
            (data.demo ? "" : '<img alt="">') + '<canvas width="256" height="256"></canvas><i></i>';
        function move(event) {
            const box = view.getBoundingClientRect();
            point.x = clamp(left + (((event.clientX - box.left) / box.width) * size) / zoom);
            point.y = clamp(topEdge + (((event.clientY - box.top) / box.height) * size) / zoom);
            probe();
        }
        view.onpointermove = move;
        view.onclick = (e) => {
            if (e.detail) move(e);
            setZoom(zoom === 8 ? 1 : zoom * 2);
        };
        view.onkeydown = (e) => {
            if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                view.click();
            }
            const shift = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[
                e.key
            ];
            if (!shift) return;
            e.preventDefault();
            point.x = clamp(point.x + shift[0]);
            point.y = clamp(point.y + shift[1]);
            setZoom(zoom);
        };
    });
    $("#plus").onclick = () => setZoom(zoom * 2);
    $("#minus").onclick = () => setZoom(zoom / 2);
    $("#fit").onclick = () => setZoom(1);
}
setup();
