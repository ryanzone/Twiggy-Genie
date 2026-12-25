// A hardback menu drawn with three.js: a thick cover on a spine, pages and a back board.
// It opens, then fades into the ordinary HTML page underneath, so the form stays a normal form.
import { useEffect, useRef } from "react";
import * as THREE from "three";

const TURN = (160 * Math.PI) / 180; // how far the cover swings
const MILLISECONDS = 1100;
const FOV = 30;
const COVER = 18; // thickness in pixels
const PAGES = 40;
const BACK = 14;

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
    pen.filter = "blur(11px)";
    pen.fillStyle = "rgba(0,0,0,0.25)";
    pen.fillRect(34, 34, 60, 60);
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
    // A rounded spine down the left side, so the edge catches the light like a real binding.
    const tube = keep(new THREE.CylinderGeometry(1, 1, 1, 24));
    const spine = new THREE.Mesh(tube, flat());
    const book = new THREE.Group(); // the whole menu, so it can be tilted
    book.add(board, paper, spine, hinge);

    // Thin lines on the page edges, so the stack reads as many sheets.
    const sheets = (vertical) => {
      const strip = document.createElement("canvas");
      strip.width = vertical ? 64 : 4;
      strip.height = vertical ? 4 : 64;
      const ink = strip.getContext("2d");
      ink.fillStyle = "#fff";
      ink.fillRect(0, 0, strip.width, strip.height);
      ink.fillStyle = "rgba(80,50,20,0.35)";
      for (let i = 0; i < 64; i += 5) ink.fillRect(vertical ? i : 0, vertical ? 0 : i, vertical ? 1 : 4, vertical ? 4 : 1);
      const texture = keep(new THREE.CanvasTexture(strip));
      texture.colorSpace = THREE.SRGBColorSpace;
      return texture;
    };
    // Right and left faces run front to back along x, top and bottom along y.
    [0, 1].forEach((i) => { paper.material[i].map = sheets(true); });
    [2, 3].forEach((i) => { paper.material[i].map = sheets(false); });
    scene.add(shadow, book);

    let progress = 0; // 0 shut, 1 open
    let frame = 0;
    let loaded = false; // fonts and artwork are ready
    const tilt = { x: 0, y: 0 }; // where the menu is looking now
    const aim = { x: 0, y: 0 }; // where the pointer is, from the middle of the menu
    let chasing = 0;

    function draw() {
      if (!page.current || !canvas.current) return; // already gone
      const { left, top, width, height } = page.current.getBoundingClientRect();
      const shut = 1 - progress;
      const wide = canvas.current.clientWidth;
      const tall = canvas.current.clientHeight;
      // It leans a few pixels towards the pointer as well as turning to face it.
      book.position.set(left + width / 2 - wide / 2 + tilt.x * 22 * shut,
                        tall / 2 - top - height / 2 - tilt.y * 16 * shut, 0);
      // Turned a little so the page edges show, then towards the pointer; it straightens as it opens.
      book.rotation.set((-0.14 + tilt.y * 0.26) * shut, (-0.18 + tilt.x * 0.4) * shut, -0.01 * shut);
      const deep = COVER / 2 + PAGES + BACK; // from the middle of the lid to the very back
      board.scale.set(width + 8, height + 14, BACK);
      board.position.set(4, 0, -COVER / 2 - PAGES - BACK / 2);
      paper.scale.set(width - 2, height - 8, PAGES);
      paper.position.z = -COVER / 2 - PAGES / 2;
      // Half hidden in the boards: a rounded back from the front face to the rear one.
      spine.scale.set((deep + COVER / 2) / 2, height + 14, (deep + COVER / 2) / 2);
      spine.scale.x = 12;
      spine.position.set(-width / 2, 0, (COVER / 2 - deep) / 2);
      spine.visible = progress < 0.05;
      lid.scale.set(width, height, COVER);
      lid.position.x = width / 2;
      hinge.position.x = -width / 2;
      hinge.rotation.y = -progress * TURN;
      shadow.scale.set(width * 2, height * 1.85, 1);
      shadow.position.set(book.position.x + 30, book.position.y - 44, -deep - 30);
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
      if (!canvas.current) return;
      renderer.setPixelRatio(devicePixelRatio);
      const { clientWidth: wide, clientHeight: tall } = canvas.current; // without any scrollbar
      renderer.setSize(wide, tall, false);
      camera.aspect = wide / tall;
      camera.position.z = tall / 2 / Math.tan((FOV / 2) * (Math.PI / 180));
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
      // Each side gets its own shade, which is what makes a box look solid.
      const shades = [0.55, 0.9, 1, 0.35, 0.75, 0.3]; // right, left, top, bottom, front, back
      board.material.forEach((face, i) => face.color.set(leather).multiplyScalar(shades[i]));
      spine.material.color.set(leather).multiplyScalar(0.7);
      // Right and bottom edges show the stack of pages; the top page matches the form's colour.
      paper.material.forEach((face, i) =>
        face.color.set(i === 4 ? css("--card") : css("--paper-edge")).multiplyScalar(i === 3 ? 0.7 : i === 0 ? 0.9 : 1));
      draw();
    }

    const refresh = () => { fit(); repaint(); };
    // Ease towards the pointer a little every frame, so the menu follows smoothly.
    const chase = () => {
      tilt.x += (aim.x - tilt.x) * 0.14;
      tilt.y += (aim.y - tilt.y) * 0.14;
      draw();
      const close = Math.abs(aim.x - tilt.x) + Math.abs(aim.y - tilt.y) < 0.002;
      chasing = close ? 0 : requestAnimationFrame(chase);
    };
    const point = (event) => {
      if (progress > 0 || !page.current || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
      const { left, top, width, height } = page.current.getBoundingClientRect();
      const within = (n) => Math.min(1, Math.max(-1, n));
      aim.x = within((event.clientX - left - width / 2) / (innerWidth / 2));
      aim.y = within((event.clientY - top - height / 2) / (innerHeight / 2));
      if (!chasing) chasing = requestAnimationFrame(chase);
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
      cancelAnimationFrame(chasing);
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
