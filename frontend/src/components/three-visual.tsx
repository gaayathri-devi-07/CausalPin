"use client";

import { useEffect, useRef, useState } from "react";
import * as THREE from "three";

type VisualKind = "lattice" | "prism" | "integrity" | "ambient";

export function ThreeVisual({ kind, unsettled = false }: { kind: VisualKind; unsettled?: boolean }) {
  const hostRef = useRef<HTMLDivElement>(null);
  const [fallback, setFallback] = useState(false);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: "low-power" });
    } catch {
      window.requestAnimationFrame(() => {
        if (host.isConnected) setFallback(true);
      });
      return;
    }

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 100);
    camera.position.z = 8;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.7));
    renderer.setClearColor(0x000000, 0);
    host.appendChild(renderer.domElement);

    const group = new THREE.Group();
    scene.add(group);
    scene.add(new THREE.AmbientLight(0xffffff, 1.4));
    const keyLight = new THREE.PointLight(unsettled ? 0xf29a85 : 0xc4b5fd, 20, 20);
    keyLight.position.set(3, 3, 5);
    scene.add(keyLight);

    const lavender = new THREE.MeshStandardMaterial({
      color: unsettled ? 0xf4a18c : 0xc4b5fd,
      emissive: unsettled ? 0x6e332c : 0x40356a,
      emissiveIntensity: 0.45,
      metalness: 0.38,
      roughness: 0.35,
      transparent: true,
      opacity: 0.86,
    });
    const pink = new THREE.MeshStandardMaterial({
      color: unsettled ? 0xff8c82 : 0xffd1dc,
      emissive: unsettled ? 0x652821 : 0x613b50,
      emissiveIntensity: 0.38,
      metalness: 0.25,
      roughness: 0.42,
    });
    const wire = new THREE.LineBasicMaterial({ color: unsettled ? 0xe59a88 : 0xbeb0f4, transparent: true, opacity: 0.4 });
    const disposable: THREE.Object3D[] = [];

    if (kind === "lattice") {
      const positions: THREE.Vector3[] = [];
      for (let row = 0; row < 5; row += 1) {
        for (let column = 0; column < 5; column += 1) {
          const point = new THREE.Vector3((column - 2) * 0.78, (row - 2) * 0.72, Math.sin(row + column) * 0.35);
          positions.push(point);
          const node = new THREE.Mesh(new THREE.IcosahedronGeometry(row === 2 && column === 2 ? 0.14 : 0.075, 1), (row + column) % 2 ? lavender : pink);
          node.position.copy(point);
          group.add(node);
          disposable.push(node);
        }
      }
      positions.forEach((point, index) => {
        const row = Math.floor(index / 5);
        const column = index % 5;
        const neighbours = [column < 4 ? index + 1 : -1, row < 4 ? index + 5 : -1].filter((value) => value >= 0);
        neighbours.forEach((next) => {
          const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([point, positions[next]]), wire);
          group.add(line);
          disposable.push(line);
        });
      });
    } else if (kind === "prism") {
      for (let index = 0; index < 5; index += 1) {
        const plane = new THREE.Mesh(
          new THREE.BoxGeometry(2.9, 0.04, 1.6),
          new THREE.MeshStandardMaterial({ color: index % 2 ? 0xc4b5fd : 0xffd1dc, transparent: true, opacity: 0.22, metalness: 0.45, roughness: 0.25, side: THREE.DoubleSide }),
        );
        plane.position.y = (index - 2) * 0.58;
        plane.position.x = index % 2 ? 0.1 : -0.1;
        plane.rotation.x = 0.18;
        group.add(plane);
        disposable.push(plane);
        const frame = new THREE.LineSegments(new THREE.EdgesGeometry(plane.geometry), wire);
        frame.position.copy(plane.position);
        frame.rotation.copy(plane.rotation);
        group.add(frame);
        disposable.push(frame);
      }
    } else if (kind === "integrity") {
      for (let index = 0; index < 3; index += 1) {
        const ring = new THREE.Mesh(
          new THREE.TorusGeometry(1.05 + index * 0.16, 0.035, 8, 84),
          index === 1 ? pink : lavender,
        );
        ring.rotation.set(index * 0.7, index * 0.6, index * 0.24);
        ring.position.x = unsettled && index === 1 ? 0.28 : 0;
        group.add(ring);
        disposable.push(ring);
      }
      const core = new THREE.Mesh(new THREE.IcosahedronGeometry(0.64, 1), lavender);
      group.add(core);
      disposable.push(core);
    } else {
      const points = new Float32Array(360 * 3);
      for (let index = 0; index < 360; index += 1) {
        points[index * 3] = (Math.random() - 0.5) * 10;
        points[index * 3 + 1] = (Math.random() - 0.5) * 6;
        points[index * 3 + 2] = (Math.random() - 0.5) * 5;
      }
      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute("position", new THREE.BufferAttribute(points, 3));
      const particles = new THREE.Points(geometry, new THREE.PointsMaterial({ color: 0xc4b5fd, size: 0.028, transparent: true, opacity: 0.7 }));
      group.add(particles);
      disposable.push(particles);
      const grid = new THREE.GridHelper(11, 22, 0x9284bf, 0x665f77);
      grid.position.y = -1.6;
      grid.material.transparent = true;
      grid.material.opacity = 0.18;
      group.add(grid);
      disposable.push(grid);
    }

    let frame = 0;
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let pointerX = 0;
    let pointerY = 0;
    const onPointerMove = (event: PointerEvent) => {
      const bounds = host.getBoundingClientRect();
      pointerX = ((event.clientX - bounds.left) / bounds.width - 0.5) * 0.2;
      pointerY = ((event.clientY - bounds.top) / bounds.height - 0.5) * 0.14;
    };
    host.addEventListener("pointermove", onPointerMove);

    const resizeObserver = new ResizeObserver((entries) => {
      const bounds = entries[0]?.contentRect;
      if (!bounds || !bounds.width || !bounds.height) return;
      renderer.setSize(bounds.width, bounds.height, false);
      camera.aspect = bounds.width / bounds.height;
      camera.updateProjectionMatrix();
    });
    resizeObserver.observe(host);

    let visible = false;
    const render = () => {
      if (!visible) return;
      if (!reducedMotion) {
        group.rotation.y += kind === "ambient" ? 0.0004 : 0.0015;
        group.rotation.x += 0.0004;
        group.rotation.y += (pointerX - group.rotation.y * 0.03) * 0.006;
        group.rotation.x += (pointerY - group.rotation.x * 0.03) * 0.006;
      }
      renderer.render(scene, camera);
      if (!reducedMotion) frame = window.requestAnimationFrame(render);
    };
    const intersectionObserver = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      if (visible && frame === 0) {
        render();
      } else if (!visible && frame !== 0) {
        window.cancelAnimationFrame(frame);
        frame = 0;
      }
    });
    intersectionObserver.observe(host);

    return () => {
      if (frame !== 0) window.cancelAnimationFrame(frame);
      resizeObserver.disconnect();
      intersectionObserver.disconnect();
      host.removeEventListener("pointermove", onPointerMove);
      disposable.forEach((object) => {
        if (object instanceof THREE.Mesh || object instanceof THREE.Line || object instanceof THREE.Points || object instanceof THREE.LineSegments) {
          object.geometry.dispose();
          const materials = Array.isArray(object.material) ? object.material : [object.material];
          materials.forEach((material) => material.dispose());
        }
      });
      lavender.dispose();
      pink.dispose();
      wire.dispose();
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, [kind, unsettled]);

  return (
    <div ref={hostRef} className="three-visual" aria-hidden="true">
      {fallback && (
        <svg className="three-fallback" viewBox="0 0 640 480" role="presentation">
          <g fill="none" stroke="currentColor" strokeOpacity=".35">
            <path d="M80 240 180 120 300 210 410 100 550 210 460 350 300 300 180 380Z" />
            <path d="M80 240 300 300 300 210 460 350M180 120 180 380M410 100 460 350" />
          </g>
          {[80, 180, 300, 410, 550, 460].map((x, i) => <circle key={i} cx={x} cy={[240, 120, 210, 100, 210, 350][i]} r="7" fill="currentColor" />)}
        </svg>
      )}
    </div>
  );
}
