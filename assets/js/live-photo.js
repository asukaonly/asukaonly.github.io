document.querySelectorAll(".live-photo").forEach((photo) => {
    const video = photo.querySelector("video");
    const button = photo.querySelector("button");
    const hint = button.querySelector("span");
    let attempt = 0;

    function stop() {
        attempt++;
        photo.classList.remove("is-playing");
        video.pause();
        if (video.readyState && video.currentTime) video.currentTime = 0;
    }

    async function play() {
        const currentAttempt = ++attempt;
        hint.textContent = "按住播放";
        if (!video.src) video.src = video.dataset.src;
        else if (video.error) video.load();

        try {
            await video.play();
            if (currentAttempt === attempt) photo.classList.add("is-playing");
        } catch {
            if (currentAttempt === attempt) {
                stop();
                hint.textContent = "播放失败，按住重试";
            }
        }
    }

    button.addEventListener("pointerdown", (event) => {
        if (!event.isPrimary || event.button !== 0) return;
        button.setPointerCapture(event.pointerId);
        play();
    });
    ["pointerup", "pointercancel", "lostpointercapture"].forEach((type) => {
        button.addEventListener(type, (event) => {
            if (event.isPrimary) stop();
        });
    });
    button.addEventListener("contextmenu", (event) => event.preventDefault());
    button.addEventListener("click", (event) => {
        // Keyboard and assistive technology can activate the button without holding it.
        if (event.detail === 0) {
            if (video.paused) play();
            else stop();
        }
    });
    button.addEventListener("blur", stop);
    window.addEventListener("blur", stop);
    video.addEventListener("ended", stop);
    video.addEventListener("error", () => {
        stop();
        hint.textContent = "播放失败，按住重试";
    });
    button.hidden = false;
});
