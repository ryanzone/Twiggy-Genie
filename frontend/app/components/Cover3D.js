// A menu cover drawn with three.js. It lies on top of an ordinary HTML page and
// turns like a real cover, so the form underneath stays a normal form.
import { useEffect, useRef } from "react";
import * as THREE from "three";

const STRIPS = 40; // the cover is cut into strips so that it can bend
const TURN = (165 * Math.PI) / 180; // how far it swings open
const MILLISECONDS = 900;
const FOV = 30;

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
    const geometry = new THREE.PlaneGeometry(1, 1, STRIPS, 1);
    // One shade of grey per corner, used to darken the parts that turn away.
    geometry.setAttribute("color", new THREE.BufferAttribute(new Float32Array(geometry.attributes.position.count * 3), 3));
    const drawing = document.createElement("canvas"); // the words on the cover
    let texture = null;
    const front = new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true });
    const back = new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, side: THREE.BackSide });
    scene.add(new THREE.Mesh(geometry, front), new THREE.Mesh(geometry, back));

    let progress = 0; // 0 shut, 1 open
    let frame = 0;

    // Bend the cover for this progress and draw it over the page.
    function draw() {
      if (!page.current) return; // the page is already gone
      const { left, top, width, height } = page.current.getBoundingClientRect();
      const position = geometry.attributes.position;
      const color = geometry.attributes.color;
      const curl = Math.sin(progress * Math.PI) * 0.9; // the loose edge lags behind
      let x = left - innerWidth / 2;
      let z = 0;
      for (let i = 0; i <= STRIPS; i += 1) {
        const angle = progress * TURN - curl * (i / STRIPS);
        const shade = 0.55 + 0.45 * Math.abs(Math.cos(angle));
        [innerHeight / 2 - top, innerHeight / 2 - top - height].forEach((y, row) => {
          const corner = row * (STRIPS + 1) + i;
          position.setXYZ(corner, x, y, z);
          color.setXYZ(corner, shade, shade, shade);
        });
        x += (Math.cos(angle) * width) / STRIPS;
        z += (Math.sin(angle) * width) / STRIPS;
      }
      position.needsUpdate = true;
      color.needsUpdate = true;
      geometry.computeBoundingSphere();
      front.opacity = back.opacity = 1 - Math.max(0, (progress - 0.7) / 0.3); // fade at the end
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

    // Paint the words on a flat canvas, in the colours of the current theme.
    function repaint() {
      if (!page.current) return;
      const { width, height } = page.current.getBoundingClientRect();
      drawing.width = width * devicePixelRatio;
      drawing.height = height * devicePixelRatio;
      const context = drawing.getContext("2d");
      context.scale(devicePixelRatio, devicePixelRatio);
      const style = getComputedStyle(page.current);
      const css = (name) => style.getPropertyValue(name).trim();
      paint(context, width, height, css);
      texture?.dispose();
      texture = new THREE.CanvasTexture(drawing);
      texture.colorSpace = THREE.SRGBColorSpace;
      front.map = texture;
      front.needsUpdate = true;
      back.color.set(css("--raised")); // the inside of the cover
      draw();
    }

    const refresh = () => { fit(); repaint(); };
    const sizes = new ResizeObserver(refresh);
    const themes = new MutationObserver(repaint);
    addEventListener("resize", refresh);
    addEventListener("scroll", draw, true);
    // Wait for the fonts, or the canvas would use a fallback font.
    let alive = true;
    document.fonts.ready.then(() => {
      if (!alive || !page.current) return;
      refresh();
      sizes.observe(page.current);
      themes.observe(document.documentElement, { attributeFilter: ["data-theme"] });
      onReady(true);
    });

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
      texture?.dispose();
      geometry.dispose();
      front.dispose();
      back.dispose();
      renderer.dispose();
    };
    // The page, paint and onReady never change while the cover is on screen.
  }, []);

  useEffect(() => {
    api.current?.turn(open ? 1 : 0);
  }, [open]);

  return <canvas ref={canvas} className="cover3d" aria-hidden="true" />;
}
