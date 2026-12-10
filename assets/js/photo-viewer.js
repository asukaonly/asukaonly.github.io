const article = document.querySelector(".post-single");
const viewer = article.querySelector(".photo-viewer");
const original = viewer.querySelector("img");
let opener;

function sizeScrollRow(row) {
    const items = Array.from(row.children);
    if (items.length < 2) return;
    const ratios = items.map(item => Number(item.style.getPropertyValue("--photo-ratio")) || 1);
    const singles = ratios.map((ratio, i) => ratio > 1 && (ratios[i - 1] > 1 || ratios[i + 1] > 1));
    let widestPair = 0;
    for (let i = 1; i < ratios.length; i++) {
        if (!singles[i - 1] && !singles[i]) {
            widestPair = Math.max(widestPair, ratios[i - 1] + ratios[i]);
        }
    }

    // The entire strip must fit both its widest landscape and its widest side-by-side pair.
    const heights = [];
    if (singles.some(Boolean)) {
        heights.push(`(100% - var(--photo-gap) - var(--peek)) / ${Math.max(...ratios)}`);
    }
    if (widestPair) {
        heights.push(`(100% - var(--pair-spacing)) / ${widestPair}`);
    }
    row.style.setProperty("--strip-height", `min(${heights.join(", ")})`);
}

for (const image of article.querySelectorAll(".entry-cover img, .post-content img")) {
    const rowItem = image.closest(".photo-row > div");
    if (rowItem) {
        const row = rowItem.parentElement;
        const setRatio = (width, height) => {
            if (!(width > 0 && height > 0)) return;
            rowItem.style.setProperty("--photo-ratio", width / height);
        };
        const width = Number(image.getAttribute("width"));
        const height = Number(image.getAttribute("height"));
        if (width && height) {
            setRatio(width, height);
        } else {
            image.addEventListener("load", () => {
                setRatio(image.naturalWidth, image.naturalHeight);
                if (row.dataset.layout === "scroll") sizeScrollRow(row);
            });
            if (image.complete) setRatio(image.naturalWidth, image.naturalHeight);
        }
    }

    if (image.closest("a, button, .live-photo") || image.matches(".in-text")) continue;
    const link = document.createElement("a");
    link.className = "photo-original";
    link.href = image.dataset.original || image.src;
    link.title = image.alt ? image.alt + " · 点击查看大图" : "点击查看大图";
    link.setAttribute("aria-label", image.alt ? "查看原图：" + image.alt : "查看原图");
    const media = image.closest("picture") || image;
    media.replaceWith(link);
    link.append(media);
}

article.querySelectorAll('.photo-row[data-layout="scroll"]').forEach(sizeScrollRow);

article.addEventListener("click", (event) => {
    const link = event.target.closest("a.photo-original, a.live-photo-original");
    if (!link || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey || !viewer.showModal) return;
    event.preventDefault();
    const image = link.querySelector("img") || link.closest(".live-photo").querySelector("img");
    opener = link;
    original.alt = image.alt;
    original.src = link.href;
    viewer.showModal();
});

viewer.querySelector("button").addEventListener("click", () => viewer.close());
viewer.addEventListener("click", (event) => {
    if (event.target === viewer) viewer.close();
});
viewer.addEventListener("close", () => {
    original.removeAttribute("src");
    opener.focus({ preventScroll: true });
});
