// A hardback menu drawn with three.js: a thick cover on a spine, pages and a back board.
// It opens, then fades into the ordinary HTML page underneath, so the form stays a normal form.
import { useEffect, useRef } from "react";
import * as THREE from "three";

const TURN = (160 * Math.PI) / 180; // how far the cover swings
const MILLISECONDS = 1100;
const FOV = 30;
const COVER = 12; // thickness in pixels
const PAGES = 14;

export default function Cover3D({ page, open, paint, onReady }) {
  const canvas = useRef(null);
  const api = useRef(null);

  useEffect(() => {
    let renderer;
    try {
      renderer = new THREE.WebGLRenderer({ canvas: canvas.current, alpha: true, antialias: true });
    } catch {
      onReady(false); // no 3D on this device: the page shows without a cover
      return;
    }
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(FOV, 1, 1, 10000);
    const drawing = document.createElement("canvas"); // the words on the cover
    const made = []; // everything to throw away afterwards
    const keep = (thing) => (made.push(thing), thing);
    const flat = (options = {}) => keep(new THREE.MeshBasicMaterial({ transparent: true, ...options }));

    // A soft shadow on the table.
    const blur = document.createElement("canvas");
    blur.width = blur.height = 128;
    const pen = blur.getContext("2d");
    pen.filter = "blur(10px)";
    pen.fillStyle = "rgba(0,0,0,0.55)";
    pen.fillRect(20, 20, 88, 88);
    const unit = keep(new THREE.PlaneGeometry(1, 1));
    const shadow = new THREE.Mesh(unit, flat({ map: keep(new THREE.CanvasTexture(blur)), depthWrite: false }));

    // The parts of the book. A box has six faces: right, left, top, bottom, front, back.
    const cube = keep(new THREE.BoxGeometry(1, 1, 1));
    const sixOf = (material) => Array.from({ length: 6 }, () => material());
    const board = new THREE.Mesh(cube, sixOf(flat));
    const paper = new THREE.Mesh(cube, sixOf(flat));
    const lid = new THREE.Mesh(cube, sixOf(flat));
    const hinge = new THREE.Group(); // turns the cover around its left edge
    hinge.add(lid);
    const book = new THREE.Group(); // the whole menu, so it can be tilted
    book.add(board, paper, hinge);
    scene.add(shadow, book);

    let progress = 0; // 0 shut, 1 open
    let frame = 0;
    let loaded = false; // fonts and artwork are ready
    const tilt = { x: 0, y: 0 }; // follows the pointer

    function draw() {
      if (!page.current) return; // the page is already gone
      const { left, top, width, height } = page.current.getBoundingClientRect();
      const shut = 1 - progress;
      book.position.set(left + width / 2 - innerWidth / 2, innerHeight / 2 - top - height / 2, 0);
      // Lying on a table: tipped back a little, straightening as it opens.
      book.rotation.set((-0.16 + tilt.y * 0.06) * shut, tilt.x * 0.1 * shut, -0.015 * shut);
      board.scale.set(width + 16, height + 16, COVER / 2);
      board.position.z = -COVER / 2 - PAGES - COVER / 4;
      paper.scale.set(width - 4, height - 10, PAGES);
      paper.position.z = -COVER / 2 - PAGES / 2;
      lid.scale.set(width, height, COVER);
      lid.position.x = width / 2;
      hinge.position.x = -width / 2;
      hinge.rotation.y = -progress * TURN;
      shadow.scale.set(width * 1.35, height * 1.3, 1);
      shadow.position.set(book.position.x + 14, book.position.y - 24, -COVER - PAGES - 20);
      // The cover's faces darken as they turn away from the light.
      const light = 0.45 + 0.55 * Math.abs(Math.cos(progress * TURN));
      lid.material[4].color.setScalar(light);

      // Near the end, cross-fade from the 3D menu to the real page.
      const shown = Math.min(1, Math.max(0, (progress - 0.65) / 0.35));
      page.current.style.opacity = shown;
      canvas.current.style.opacity = 1 - shown;
      renderer.render(scene, camera);
    }

    // Match the window, so that one unit in the scene is one pixel on screen.
    function fit() {
      renderer.setPixelRatio(devicePixelRatio);
      renderer.setSize(innerWidth, innerHeight, false);
      camera.aspect = innerWidth / innerHeight;
      camera.position.z = innerHeight / 2 / Math.tan((FOV / 2) * (Math.PI / 180));
      camera.updateProjectionMatrix();
    }

    // Paint the front of the cover, and colour the other parts for this theme.
    function repaint() {
      if (!loaded || !page.current) return; // the artwork may still be on its way
      const { width, height } = page.current.getBoundingClientRect();
      drawing.width = width * devicePixelRatio;
      drawing.height = height * devicePixelRatio;
      const context = drawing.getContext("2d");
      context.scale(devicePixelRatio, devicePixelRatio);
      const style = getComputedStyle(page.current);
      const css = (name) => style.getPropertyValue(name).trim();
      paint(context, width, height, css);

      lid.material[4].map?.dispose();
      const texture = new THREE.CanvasTexture(drawing);
      texture.colorSpace = THREE.SRGBColorSpace;
      texture.anisotropy = renderer.capabilities.getMaxAnisotropy();
      lid.material[4].map = texture;
      lid.material[4].needsUpdate = true;

      const leather = css("--leather");
      lid.material.forEach((face, i) => i !== 4 && face.color.set(leather).multiplyScalar(i === 5 ? 0.9 : 0.6));
      board.material.forEach((face, i) => face.color.set(leather).multiplyScalar(i === 4 ? 0.8 : 0.5));
      // Right and bottom edges show the stack of pages; the top page matches the form's colour.
      paper.material.forEach((face, i) => face.color.set(i === 4 ? css("--card") : css("--paper-edge")));
      draw();
    }

    const refresh = () => { fit(); repaint(); };
    const point = (event) => {
      if (progress > 0 || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
      tilt.x = (event.clientX / innerWidth) * 2 - 1;
      tilt.y = (event.clientY / innerHeight) * 2 - 1;
      draw();
    };
    const sizes = new ResizeObserver(refresh);
    const themes = new MutationObserver(repaint);
    addEventListener("resize", refresh);
    addEventListener("scroll", draw, true);
    addEventListener("pointermove", point);
    // Wait for the fonts and pictures, or the cover would be drawn without them.
    let alive = true;
    Promise.all([document.fonts.ready, paint.load?.()]).then(() => {
      if (!alive || !page.current) return;
      loaded = true;
      refresh();
      sizes.observe(page.current);
      themes.observe(document.documentElement, { attributeFilter: ["data-theme"] });
      onReady(true);
    }).catch(() => alive && onReady(false));

    api.current = {
      turn(target) {
        cancelAnimationFrame(frame);
        const from = progress;
        const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
        const start = performance.now();
        const step = (now) => {
          const t = calm ? 1 : Math.min(1, (now - start) / MILLISECONDS);
          const eased = t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2;
          progress = from + (target - from) * eased;
          draw();
          if (t < 1) frame = requestAnimationFrame(step);
        };
        frame = requestAnimationFrame(step);
      },
    };

    return () => {
      alive = false;
      api.current = null;
      cancelAnimationFrame(frame);
      sizes.disconnect();
      themes.disconnect();
      removeEventListener("resize", refresh);
      removeEventListener("scroll", draw, true);
      removeEventListener("pointermove", point);
      lid.material[4].map?.dispose();
      made.forEach((thing) => thing.dispose());
      renderer.dispose();
    };
    // The page, paint and onReady never change while the cover is on screen.
  }, []);

  useEffect(() => {
    api.current?.turn(open ? 1 : 0);
  }, [open]);

  return <canvas ref={canvas} className="cover3d" aria-hidden="true" />;
}
