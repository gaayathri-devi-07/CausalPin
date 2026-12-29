"use client";

import { useEffect, useRef, useState } from "react";
import { BadgeCheck, ClipboardCheck, GitFork, ShieldCheck } from "lucide-react";
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";

import { useTheme } from "@/components/theme-provider";

type VisualKind = "lattice" | "prism" | "integrity" | "ambient";
type TopologyNode = {
  id: string;
  label: string;
  position: THREE.Vector3;
  fault?: boolean;
};
type TopologyEdge = {
  from: string;
  to: string;
  fault?: boolean;
  speed: number;
};

const topologyNodes: TopologyNode[] = [
  {
    id: "client",
    label: "CLIENT TRAFFIC",
    position: new THREE.Vector3(-4.2, 1.65, 1.25),
  },
  {
    id: "gateway",
    label: "API GATEWAY",
    position: new THREE.Vector3(-2.1, 1.65, 1.25),
  },
  {
    id: "auth",
    label: "AUTH SERVICE",
    position: new THREE.Vector3(0, 1.65, 1.25),
  },
  {
    id: "orders",
    label: "ORDER SERVICE",
    position: new THREE.Vector3(2.1, 1.65, 1.25),
  },
  {
    id: "checkout",
    label: "CHECKOUT API",
    position: new THREE.Vector3(4.2, 1.65, 1.25),
  },
  {
    id: "primary",
    label: "PRIMARY DATABASE",
    position: new THREE.Vector3(-2.1, 0, 0),
    fault: true,
  },
  { id: "redis", label: "REDIS CACHE", position: new THREE.Vector3(0, 0, 0) },
  {
    id: "queue",
    label: "MESSAGE QUEUE",
    position: new THREE.Vector3(2.1, 0, 0),
  },
  {
    id: "inventory",
    label: "INVENTORY DB",
    position: new THREE.Vector3(4.2, 0, 0),
    fault: true,
  },
  {
    id: "symptom",
    label: "FRONTEND SYMPTOM ALERT",
    position: new THREE.Vector3(2.1, -1.65, -1.25),
    fault: true,
  },
];

const topologyEdges: TopologyEdge[] = [
  { from: "client", to: "gateway", speed: 0.21 },
  { from: "gateway", to: "auth", speed: 0.19 },
  { from: "auth", to: "orders", speed: 0.22 },
  { from: "orders", to: "checkout", speed: 0.18 },
  { from: "checkout", to: "primary", speed: 0.15 },
  { from: "checkout", to: "redis", speed: 0.2 },
  { from: "checkout", to: "queue", speed: 0.17 },
  { from: "primary", to: "inventory", fault: true, speed: 0.12 },
  { from: "inventory", to: "symptom", fault: true, speed: 0.1 },
  { from: "primary", to: "symptom", fault: true, speed: 0.14 },
];

const nodeById = new Map(topologyNodes.map((node) => [node.id, node]));

export function ThreeVisual({
  kind,
  unsettled = false,
  appearance = "auto",
  still = false,
}: {
  kind: VisualKind;
  unsettled?: boolean;
  appearance?: "auto" | "dark";
  still?: boolean;
}) {
  const hostRef = useRef<HTMLDivElement>(null);
  const labelsRef = useRef(new Map<string, HTMLDivElement>());
  const [fallback, setFallback] = useState(false);
  const { theme } = useTheme();
  const visualTheme = appearance === "dark" ? "dark" : theme;

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;
    const nodeLabelRefs = labelsRef.current;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({
        alpha: true,
        antialias: true,
        powerPreference: "low-power",
      });
    } catch {
      window.requestAnimationFrame(() => {
        if (host.isConnected) setFallback(true);
      });
      return;
    }

    const isDark = visualTheme === "dark";
    const colors = {
      glass: isDark ? 0x292832 : 0xe9e5e0,
      edge: isDark ? 0xaaa2c5 : 0x817c88,
      healthy: isDark ? 0xcac5dc : 0x8e879d,
      fault: isDark ? 0xd5a36d : 0xa9774c,
      faultGlow: isDark ? 0x7d5535 : 0xc29568,
      lavender: isDark ? 0xc4b5fd : 0x8878b9,
      floor: isDark ? 0x1d1b23 : 0xe8e3dc,
      grid: isDark ? 0x403c4b : 0xcac4bb,
      text: isDark ? 0xd8d4e4 : 0x4f4a54,
    };

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(36, 1, 0.1, 80);
    camera.position.set(7.5, 6.4, 12.5);
    camera.lookAt(0, 0, 0);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.6));
    renderer.setClearColor(0x000000, 0);
    host.appendChild(renderer.domElement);

    scene.add(
      new THREE.AmbientLight(isDark ? 0xd7d0f0 : 0xffffff, isDark ? 1.5 : 1.8),
    );
    const keyLight = new THREE.DirectionalLight(
      isDark ? 0xd4caff : 0xffffff,
      isDark ? 2.4 : 2.8,
    );
    keyLight.position.set(-4, 8, 7);
    scene.add(keyLight);
    const rimLight = new THREE.PointLight(
      isDark ? 0xa99aeb : 0xb7a6d9,
      isDark ? 28 : 18,
      18,
    );
    rimLight.position.set(4, 3, -3);
    scene.add(rimLight);

    const floor = new THREE.Mesh(
      new THREE.PlaneGeometry(16, 11),
      new THREE.MeshBasicMaterial({
        color: colors.floor,
        transparent: true,
        opacity: isDark ? 0.19 : 0.34,
        side: THREE.DoubleSide,
      }),
    );
    floor.rotation.x = -Math.PI / 2;
    floor.position.set(0, -0.75, -0.1);
    scene.add(floor);
    const grid = new THREE.GridHelper(16, 32, colors.grid, colors.grid);
    grid.position.set(0, -0.73, -0.1);
    const gridMaterials = Array.isArray(grid.material)
      ? grid.material
      : [grid.material];
    gridMaterials.forEach((material) => {
      material.transparent = true;
      material.opacity = isDark ? 0.34 : 0.56;
    });
    scene.add(grid);

    const root = new THREE.Group();
    scene.add(root);
    const nodeObjects = new Map<string, THREE.Group>();
    const nodeMaterials: THREE.MeshPhysicalMaterial[] = [];

    for (const node of topologyNodes) {
      const nodeGroup = new THREE.Group();
      nodeGroup.position.copy(node.position);
      root.add(nodeGroup);
      nodeObjects.set(node.id, nodeGroup);

      const glassMaterial = new THREE.MeshPhysicalMaterial({
        color: node.fault ? colors.fault : colors.glass,
        emissive: node.fault ? colors.faultGlow : colors.lavender,
        emissiveIntensity: node.fault ? 0.12 : 0.06,
        transparent: true,
        opacity: isDark ? 0.46 : 0.54,
        metalness: 0.48,
        roughness: 0.28,
        transmission: 0.12,
        thickness: 0.55,
        clearcoat: 0.8,
      });
      nodeMaterials.push(glassMaterial);
      const cube = new THREE.Mesh(
        new RoundedBoxGeometry(0.88, 0.62, 0.58, 4, 0.09),
        glassMaterial,
      );
      nodeGroup.add(cube);

      const frame = new THREE.LineSegments(
        new THREE.EdgesGeometry(
          new RoundedBoxGeometry(0.9, 0.64, 0.6, 4, 0.09),
        ),
        new THREE.LineBasicMaterial({
          color: node.fault ? colors.fault : colors.edge,
          transparent: true,
          opacity: node.fault ? 0.82 : 0.46,
        }),
      );
      nodeGroup.add(frame);

      const hardwareMaterial = new THREE.MeshStandardMaterial({
        color: node.fault ? colors.fault : colors.healthy,
        transparent: true,
        opacity: isDark ? 0.48 : 0.42,
        metalness: 0.76,
        roughness: 0.36,
      });
      const serverStack = new THREE.Group();
      for (let layer = 0; layer < 3; layer += 1) {
        const cylinder = new THREE.Mesh(
          new THREE.CylinderGeometry(0.12, 0.12, 0.1, 12),
          hardwareMaterial,
        );
        cylinder.position.set(-0.2 + layer * 0.19, -0.02 + layer * 0.08, 0.15);
        serverStack.add(cylinder);
        const indicator = new THREE.Mesh(
          new THREE.SphereGeometry(0.018, 8, 8),
          new THREE.MeshBasicMaterial({
            color: layer === 1 && node.fault ? colors.fault : colors.lavender,
          }),
        );
        indicator.position.set(-0.2 + layer * 0.19, 0.02 + layer * 0.08, 0.25);
        serverStack.add(indicator);
      }
      nodeGroup.add(serverStack);
    }

    const edgeLines: THREE.Line[] = [];
    const pulses: Array<{
      mesh: THREE.Mesh;
      curve: THREE.QuadraticBezierCurve3;
      speed: number;
      offset: number;
    }> = [];
    for (const [index, edge] of topologyEdges.entries()) {
      const from = nodeById.get(edge.from);
      const to = nodeById.get(edge.to);
      if (!from || !to) continue;
      const start = from.position.clone();
      const end = to.position.clone();
      const midpoint = start.clone().add(end).multiplyScalar(0.5);
      midpoint.y += edge.fault ? -0.12 : 0.15;
      const curve = new THREE.QuadraticBezierCurve3(start, midpoint, end);
      const lineMaterial = new THREE.LineBasicMaterial({
        color: edge.fault ? colors.fault : colors.healthy,
        transparent: true,
        opacity: edge.fault ? 0.52 : 0.29,
      });
      const line = new THREE.Line(
        new THREE.BufferGeometry().setFromPoints(curve.getPoints(32)),
        lineMaterial,
      );
      root.add(line);
      edgeLines.push(line);

      const pulseMaterial = new THREE.MeshBasicMaterial({
        color: edge.fault ? colors.fault : colors.lavender,
        transparent: true,
        opacity: edge.fault ? 0.94 : 0.78,
      });
      const pulse = new THREE.Mesh(
        new THREE.SphereGeometry(edge.fault ? 0.055 : 0.04, 12, 12),
        pulseMaterial,
      );
      const offset = (index * 0.19) % 1;
      pulse.position.copy(curve.getPoint(offset));
      root.add(pulse);
      pulses.push({
        mesh: pulse,
        curve,
        speed: edge.speed,
        offset,
      });
    }

    const primary = nodeById.get("primary")!.position;
    const targeting = new THREE.Group();
    targeting.position.copy(primary).add(new THREE.Vector3(0, -0.4, 0));
    root.add(targeting);
    const ringMaterial = new THREE.MeshBasicMaterial({
      color: colors.lavender,
      transparent: true,
      opacity: 0.58,
    });
    const rings: THREE.Mesh[] = [];
    for (const [index, radius] of [0.54, 0.78, 1.02].entries()) {
      const ring = new THREE.Mesh(
        new THREE.TorusGeometry(radius, 0.012, 8, 96),
        ringMaterial,
      );
      ring.rotation.x = -Math.PI / 2;
      ring.position.y = index * 0.006;
      targeting.add(ring);
      rings.push(ring);
    }

    const beam = new THREE.Mesh(
      new THREE.CylinderGeometry(0.025, 0.17, 1.1, 24, 1, true),
      new THREE.MeshBasicMaterial({
        color: colors.lavender,
        transparent: true,
        opacity: 0.14,
        side: THREE.DoubleSide,
        depthWrite: false,
      }),
    );
    beam.position.copy(primary).add(new THREE.Vector3(0, 0.72, 0));
    root.add(beam);

    const pin = new THREE.Group();
    pin.position.copy(primary).add(new THREE.Vector3(0, 1.56, 0));
    root.add(pin);
    const pinMaterial = new THREE.MeshStandardMaterial({
      color: isDark ? 0x484650 : 0xa7a19e,
      metalness: 0.9,
      roughness: 0.24,
    });
    const shaft = new THREE.Mesh(
      new THREE.CylinderGeometry(0.045, 0.055, 0.78, 16),
      pinMaterial,
    );
    shaft.position.y = 0.38;
    pin.add(shaft);
    const cap = new THREE.Mesh(
      new THREE.CylinderGeometry(0.12, 0.12, 0.1, 20),
      pinMaterial,
    );
    cap.position.y = 0.78;
    pin.add(cap);
    const tip = new THREE.Mesh(
      new THREE.ConeGeometry(0.085, 0.2, 20),
      pinMaterial,
    );
    tip.rotation.x = Math.PI;
    tip.position.y = -0.1;
    pin.add(tip);

    const pointer = new THREE.Vector2();
    const onPointerMove = (event: PointerEvent) => {
      const bounds = host.getBoundingClientRect();
      pointer.x = ((event.clientX - bounds.left) / bounds.width - 0.5) * 0.17;
      pointer.y = ((event.clientY - bounds.top) / bounds.height - 0.5) * 0.12;
    };
    host.addEventListener("pointermove", onPointerMove);

    const reducedMotion =
      still || window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const clock = new THREE.Clock();
    let visible = false;
    let frame = 0;
    const animate = () => {
      if (!visible) {
        frame = 0;
        return;
      }
      const time = clock.getElapsedTime();
      if (!reducedMotion) {
        root.rotation.y += (pointer.x - root.rotation.y) * 0.025;
        root.rotation.x += (pointer.y - root.rotation.x) * 0.025;
        root.position.y = Math.sin(time * 0.72) * 0.045;
        pin.position.y = primary.y + 1.56 + Math.sin(time * 1.1) * 0.06;
        rings.forEach((ring, index) => {
          ring.rotation.z = time * (index % 2 ? -0.12 : 0.12);
          const scale = 1 + Math.sin(time * 1.4 + index) * 0.025;
          ring.scale.setScalar(scale);
        });
        pulses.forEach(({ mesh, curve, speed, offset }) => {
          const progress = (time * speed + offset) % 1;
          mesh.position.copy(curve.getPoint(progress));
        });
        nodeMaterials.forEach((material, index) => {
          material.opacity =
            (isDark ? 0.4 : 0.5) + Math.sin(time * 1.3 + index * 0.47) * 0.025;
        });
      }
      camera.updateMatrixWorld();
      for (const node of topologyNodes) {
        const labelElement = nodeLabelRefs.get(node.id);
        if (!labelElement) continue;
        const projected = node.position
          .clone()
          .add(root.position)
          .project(camera);
        labelElement.style.left = `${(projected.x * 0.5 + 0.5) * host.clientWidth}px`;
        labelElement.style.top = `${(-projected.y * 0.5 + 0.5) * host.clientHeight + 23}px`;
      }
      renderer.render(scene, camera);
      if (!reducedMotion) frame = window.requestAnimationFrame(animate);
      else frame = 0;
    };

    const resizeObserver = new ResizeObserver((entries) => {
      const bounds = entries[0]?.contentRect;
      if (!bounds || !bounds.width || !bounds.height) return;
      renderer.setSize(bounds.width, bounds.height, false);
      camera.aspect = bounds.width / bounds.height;
      camera.updateProjectionMatrix();
      if (visible && reducedMotion) animate();
    });
    resizeObserver.observe(host);

    const intersectionObserver = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      if (visible && frame === 0) frame = window.requestAnimationFrame(animate);
      else if (!visible && frame !== 0) {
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
      scene.traverse((object) => {
        if (
          object instanceof THREE.Mesh ||
          object instanceof THREE.Line ||
          object instanceof THREE.LineSegments
        ) {
          object.geometry.dispose();
          const materials = Array.isArray(object.material)
            ? object.material
            : [object.material];
          materials.forEach((material) => material.dispose());
        }
      });
      renderer.dispose();
      renderer.domElement.remove();
      nodeLabelRefs.clear();
    };
  }, [kind, visualTheme, unsettled, still]);

  return (
    <div
      ref={hostRef}
      className={`three-visual topology-${kind} ${visualTheme === "light" ? "theme-light" : "theme-dark"}`}
      aria-label={
        still
          ? "Illustrative service topology"
          : "Illustrative animated service topology"
      }
    >
      {topologyNodes.map((node) => (
        <div
          key={node.id}
          ref={(element) => {
            if (element) labelsRef.current.set(node.id, element);
            else labelsRef.current.delete(node.id);
          }}
          className={`topology-node-label ${node.fault ? "fault-node-label" : ""}`}
          aria-hidden="true"
        >
          {node.label}
        </div>
      ))}
      {kind === "lattice" && (
        <div className="topology-panels" aria-hidden="true">
          <div className="topology-panel ledger-panel">
            <ShieldCheck size={13} />
            <span>TRUSTGUARD EVIDENCE LEDGER</span>
            <i />
            <i />
            <i />
          </div>
          <div className="topology-panel seal-panel">
            <BadgeCheck size={13} />
            <span>ED25519 PROOF SEAL</span>
          </div>
          <div className="topology-panel review-panel">
            <ClipboardCheck size={13} />
            <span>GUI-0069 QA REVIEW GATE</span>
            <i />
            <i />
          </div>
          <div className="topology-panel trace-panel">
            <GitFork size={13} />
            <span>CAUSAL DOMINO TRACE</span>
            <b />
            <b />
            <b />
          </div>
          <div className="root-cause-callout">
            <span>ROOT CAUSE: PRIMARY DB LOCKOUT</span>
            <small>PINNED · ILLUSTRATIVE TOPOLOGY</small>
          </div>
        </div>
      )}
      {fallback && (
        <svg
          className="three-fallback"
          viewBox="0 0 640 480"
          role="presentation"
        >
          <g fill="none" stroke="currentColor" strokeOpacity=".35">
            <path d="M75 110h150l85 115h150M225 110l-20 180h255M310 225l-50 125h200" />
            <path d="M70 95h42v32H70zm145 0h42v32h-42zm75 115h42v32h-42zm145-110h42v32h-42zM185 275h42v32h-42zm280 0h42v32h-42z" />
          </g>
        </svg>
      )}
    </div>
  );
}
