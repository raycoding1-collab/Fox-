(() => {
  const DEFAULT_MANIFEST = {
    stills: [
      { id: "still_01_spring_wide_8k", title: "Spring — Blossom Island", detail: "7680×4320 · Morning haze & sakura" },
      { id: "still_02_spring_eye_macro_8k", title: "Spring — Eye & Fur Macro", detail: "7680×4320 · Amber iris, cornea & fur strands" },
      { id: "still_03_summer_wide_8k", title: "Summer — Dusk After Rain", detail: "7680×4320 · Rain dimples & fireflies" },
      { id: "still_04_summer_water_edge_8k", title: "Summer — Jade Water & Pebbles", detail: "7680×4320 · Shallow caustics & stone lantern" },
      { id: "still_05_autumn_wide_8k", title: "Autumn — Crimson God Rays", detail: "7680×4320 · Mist & spinning red leaves" },
      { id: "still_06_autumn_armor_macro_8k", title: "Autumn — Do-Maru & Odoshi Macro", detail: "7680×4320 · Urushi lacquer, indigo silk & brass mon" },
      { id: "still_07_winter_wide_8k", title: "Winter — Blue Hour Lantern", detail: "7680×4320 · Snow, shoreline ice & warm flame" },
      { id: "still_08_winter_fur_macro_8k", title: "Winter — White Fur & Breath Macro", detail: "7680×4320 · Huang guard hairs & frost" }
    ],
    orbit: {
      frameCount: 72,
      pattern: "orbit/orbit_{index}.jpg"
    }
  };

  let manifest = DEFAULT_MANIFEST;
  let viewer = null;
  let activeStillIdx = 0;

  // Orbit state
  let orbitIdx = 0;
  let dragging = false;
  let lastX = 0;
  let accumPx = 0;
  let autoSpin = false;
  let spinTimer = null;
  const orbitCache = new Map();

  function pad4(n) {
    return String(n).padStart(4, "0");
  }

  function orbitSrc(idx) {
    const count = manifest.orbit.frameCount || 72;
    const wrapped = ((idx % count) + count) % count;
    return manifest.orbit.pattern.replace("{index}", pad4(wrapped + 1));
  }

  function renderOrbitFrame(idx) {
    const count = manifest.orbit.frameCount || 72;
    orbitIdx = ((idx % count) + count) % count;
    const img = document.getElementById("orbit-img");
    const angleEl = document.getElementById("orbit-angle");
    const src = orbitSrc(orbitIdx);
    if (img) img.src = src;
    if (angleEl) {
      const deg = Math.round((orbitIdx / count) * 360);
      angleEl.textContent = `${deg}° · Frame ${orbitIdx + 1} / ${count}`;
    }
    // Preload neighbors for buttery dragging on desktop & mobile
    for (let d = -2; d <= 2; d++) {
      const s = orbitSrc(orbitIdx + d);
      if (!orbitCache.has(s)) {
        const pre = new Image();
        pre.src = s;
        orbitCache.set(s, pre);
      }
    }
  }

  function initOrbitViewer() {
    const stage = document.getElementById("orbit-stage");
    const hint = document.getElementById("orbit-hint");
    if (!stage) return;

    const pxPerFrame = 8;
    const onDown = (clientX) => {
      dragging = true;
      lastX = clientX;
      accumPx = 0;
      stage.classList.add("dragging");
      if (hint) hint.classList.add("hidden");
      if (autoSpin) toggleAutoOrbit();
    };
    const onMove = (clientX) => {
      if (!dragging) return;
      const dx = clientX - lastX;
      lastX = clientX;
      accumPx += dx;
      const steps = Math.trunc(accumPx / pxPerFrame);
      if (steps !== 0) {
        accumPx -= steps * pxPerFrame;
        renderOrbitFrame(orbitIdx + steps);
      }
    };
    const onUp = () => {
      dragging = false;
      stage.classList.remove("dragging");
    };

    stage.addEventListener("pointerdown", (e) => {
      stage.setPointerCapture(e.pointerId);
      onDown(e.clientX);
    });
    stage.addEventListener("pointermove", (e) => onMove(e.clientX));
    stage.addEventListener("pointerup", onUp);
    stage.addEventListener("pointercancel", onUp);

    stage.addEventListener("keydown", (e) => {
      if (e.key === "ArrowLeft") renderOrbitFrame(orbitIdx - 1);
      if (e.key === "ArrowRight") renderOrbitFrame(orbitIdx + 1);
    });

    document.getElementById("btn-orbit-prev")?.addEventListener("click", () => renderOrbitFrame(orbitIdx - 1));
    document.getElementById("btn-orbit-next")?.addEventListener("click", () => renderOrbitFrame(orbitIdx + 1));
    document.getElementById("btn-orbit-play")?.addEventListener("click", toggleAutoOrbit);

    renderOrbitFrame(0);
  }

  function toggleAutoOrbit() {
    const btn = document.getElementById("btn-orbit-play");
    autoSpin = !autoSpin;
    if (autoSpin) {
      if (btn) btn.textContent = "Pause";
      spinTimer = window.setInterval(() => renderOrbitFrame(orbitIdx + 1), 90);
    } else {
      if (btn) btn.textContent = "Auto-Orbit";
      if (spinTimer) window.clearInterval(spinTimer);
      spinTimer = null;
    }
  }

  function openStill(index) {
    activeStillIdx = index;
    const item = manifest.stills[index];
    const caption = document.getElementById("still-caption");
    if (caption) caption.textContent = `${item.title} — ${item.detail}`;

    document.querySelectorAll(".still-chip").forEach((el, i) => {
      el.classList.toggle("active", i === index);
      el.setAttribute("aria-selected", String(i === index));
    });

    const dziUrl = `stills/${item.id}.dzi`;
    if (viewer) {
      viewer.open(dziUrl);
    }
  }

  function initDeepZoom() {
    const strip = document.getElementById("still-selector");
    if (strip) {
      strip.innerHTML = "";
      manifest.stills.forEach((st, idx) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "still-chip" + (idx === 0 ? " active" : "");
        btn.setAttribute("role", "option");
        btn.innerHTML = `${st.title}<span>${st.detail}</span>`;
        btn.addEventListener("click", () => openStill(idx));
        strip.appendChild(btn);
      });
    }

    if (typeof window.OpenSeadragon === "function") {
      viewer = window.OpenSeadragon({
        id: "osd-viewer",
        prefixUrl: "https://cdn.jsdelivr.net/npm/openseadragon@5.0.1/build/openseadragon/images/",
        showNavigationControl: true,
        maxZoomPixelRatio: 2.5,
        visibilityRatio: 0.7,
        constrainDuringPan: true,
        gestureSettingsTouch: { pinchToZoom: true, flickEnabled: true }
      });
      openStill(0);
    }

    document.getElementById("btn-zoom-fit")?.addEventListener("click", () => viewer?.viewport.goHome());
    document.getElementById("btn-zoom-100")?.addEventListener("click", () => {
      if (!viewer) return;
      const tiled = viewer.world.getItemAt(0);
      if (!tiled) return;
      const zoom100 = tiled.imageToViewportZoom(1.0);
      viewer.viewport.zoomTo(zoom100);
    });
    document.getElementById("btn-fullscreen")?.addEventListener("click", () => {
      viewer?.setFullScreen(!viewer.isFullPage());
    });
  }

  function initTabs() {
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const mode = btn.dataset.mode;
        document.querySelectorAll(".tab-btn").forEach((b) => {
          const active = b.dataset.mode === mode;
          b.classList.toggle("active", active);
          b.setAttribute("aria-selected", String(active));
        });
        document.querySelectorAll(".viewer-panel").forEach((p) => {
          p.classList.toggle("active", p.id === `panel-${mode}`);
        });
      });
    });
  }

  async function boot() {
    try {
      const res = await fetch("manifest.json", { cache: "no-store" });
      if (res.ok) manifest = await res.json();
    } catch (_err) {
      // Fallback to DEFAULT_MANIFEST
    }
    initTabs();
    initDeepZoom();
    initOrbitViewer();
  }

  window.addEventListener("DOMContentLoaded", boot);
})();
