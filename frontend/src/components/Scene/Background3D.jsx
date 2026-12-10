import React, { useEffect, useMemo, useRef } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';

/*
 * Full-screen 3D backdrop: tumbling gold coins, a glass bank card, glowing orbs
 * and a particle field, with camera parallax that follows the mouse.
 * Rendered behind the UI (pointer-events: none), lighting is generated locally
 * (no HDR download), and motion stops for users who prefer reduced motion.
 */

const prefersReducedMotion =
  typeof window !== 'undefined' &&
  window.matchMedia &&
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;

// Mouse position in [-1, 1], tracked on window because the canvas ignores pointer events
const mouse = { x: 0, y: 0 };

function StudioEnvironment() {
  const { gl, scene } = useThree();
  useEffect(() => {
    const pmrem = new THREE.PMREMGenerator(gl);
    const envTexture = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environment = envTexture;
    return () => {
      scene.environment = null;
      envTexture.dispose();
      pmrem.dispose();
    };
  }, [gl, scene]);
  return null;
}

function CameraRig() {
  useFrame(({ camera }, delta) => {
    const k = Math.min(1, delta * 2);
    camera.position.x += (mouse.x * 0.9 - camera.position.x) * k;
    camera.position.y += (mouse.y * 0.6 - camera.position.y) * k;
    camera.lookAt(0, 0, 0);
  });
  return null;
}

const goldMaterial = new THREE.MeshStandardMaterial({
  color: '#f5c26b',
  metalness: 1,
  roughness: 0.22,
});
const goldFaceMaterial = new THREE.MeshStandardMaterial({
  color: '#d9a24a',
  metalness: 1,
  roughness: 0.42,
});
const coinGeometry = new THREE.CylinderGeometry(0.5, 0.5, 0.08, 64);
const coinFaceGeometry = new THREE.CylinderGeometry(0.38, 0.38, 0.086, 64);
const coinRimGeometry = new THREE.TorusGeometry(0.44, 0.018, 12, 64);

function Coin({ position, scale, speed, phase }) {
  const ref = useRef();
  useFrame(({ clock }) => {
    const t = clock.getElapsedTime() * speed + phase;
    ref.current.rotation.x = Math.PI / 2 + Math.sin(t * 0.7) * 0.5;
    ref.current.rotation.z = t * 0.6;
    ref.current.position.y = position[1] + Math.sin(t) * 0.35;
  });
  return (
    <group ref={ref} position={position} scale={scale}>
      <mesh geometry={coinGeometry} material={goldMaterial} />
      <mesh geometry={coinFaceGeometry} material={goldFaceMaterial} />
      <mesh geometry={coinRimGeometry} material={goldMaterial} rotation={[Math.PI / 2, 0, 0]} position={[0, 0.044, 0]} />
      <mesh geometry={coinRimGeometry} material={goldMaterial} rotation={[Math.PI / 2, 0, 0]} position={[0, -0.044, 0]} />
    </group>
  );
}

function roundedRectShape(width, height, radius) {
  const x = -width / 2;
  const y = -height / 2;
  const shape = new THREE.Shape();
  shape.moveTo(x + radius, y);
  shape.lineTo(x + width - radius, y);
  shape.quadraticCurveTo(x + width, y, x + width, y + radius);
  shape.lineTo(x + width, y + height - radius);
  shape.quadraticCurveTo(x + width, y + height, x + width - radius, y + height);
  shape.lineTo(x + radius, y + height);
  shape.quadraticCurveTo(x, y + height, x, y + height - radius);
  shape.lineTo(x, y + radius);
  shape.quadraticCurveTo(x, y, x + radius, y);
  return shape;
}

function BankCard() {
  const ref = useRef();
  const { viewport } = useThree();
  const geometry = useMemo(() => {
    const g = new THREE.ExtrudeGeometry(roundedRectShape(3.4, 2.14, 0.18), {
      depth: 0.05,
      bevelEnabled: true,
      bevelThickness: 0.02,
      bevelSize: 0.02,
      bevelSegments: 4,
      curveSegments: 16,
    });
    g.center();
    return g;
  }, []);

  // Keep the card to the right on wide screens, centred and further back on narrow ones
  const wide = viewport.width > 9;
  const baseX = wide ? Math.min(3.6, viewport.width * 0.3) : 0;
  const baseZ = wide ? -0.5 : -3;

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    ref.current.rotation.y = -0.55 + Math.sin(t * 0.35) * 0.35 + mouse.x * 0.25;
    ref.current.rotation.x = 0.25 + Math.sin(t * 0.5) * 0.08 - mouse.y * 0.15;
    ref.current.position.y = 0.2 + Math.sin(t * 0.8) * 0.15;
  });

  return (
    <group ref={ref} position={[baseX, 0.2, baseZ]}>
      <mesh geometry={geometry}>
        <meshPhysicalMaterial
          color="#7fd8ff"
          metalness={0.1}
          roughness={0.12}
          transmission={0.9}
          thickness={0.6}
          ior={1.45}
          clearcoat={1}
          clearcoatRoughness={0.08}
          transparent
          opacity={0.95}
        />
      </mesh>
      {/* EMV chip */}
      <mesh position={[-1.05, 0.25, 0.06]}>
        <boxGeometry args={[0.46, 0.34, 0.02]} />
        <meshStandardMaterial color="#f5c26b" metalness={1} roughness={0.25} />
      </mesh>
      {/* Card number groups */}
      {[-1.15, -0.45, 0.25, 0.95].map((x) => (
        <mesh key={x} position={[x + 0.15, -0.3, 0.06]}>
          <boxGeometry args={[0.5, 0.08, 0.01]} />
          <meshStandardMaterial color="#e8f4ff" metalness={0.6} roughness={0.3} emissive="#9fdcff" emissiveIntensity={0.25} />
        </mesh>
      ))}
      {/* Contactless rings */}
      {[0.12, 0.2, 0.28].map((r) => (
        <mesh key={r} position={[1.2, 0.55, 0.06]} rotation={[0, 0, -Math.PI / 2]}>
          <torusGeometry args={[r, 0.012, 8, 32, Math.PI / 1.6]} />
          <meshStandardMaterial color="#ffffff" emissive="#3ee6c4" emissiveIntensity={0.6} />
        </mesh>
      ))}
    </group>
  );
}

function GlowOrb({ position, color, size, speed }) {
  const ref = useRef();
  useFrame(({ clock }) => {
    const t = clock.getElapsedTime() * speed;
    ref.current.position.x = position[0] + Math.sin(t) * 0.6;
    ref.current.position.y = position[1] + Math.cos(t * 0.8) * 0.4;
  });
  return (
    <group ref={ref} position={position}>
      <mesh>
        <sphereGeometry args={[size, 32, 32]} />
        <meshBasicMaterial color={color} transparent opacity={0.85} />
      </mesh>
      <pointLight color={color} intensity={6} distance={7} />
    </group>
  );
}

function Particles({ count = 900 }) {
  const ref = useRef();
  const positions = useMemo(() => {
    const p = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      p[i * 3] = (Math.random() - 0.5) * 30;
      p[i * 3 + 1] = (Math.random() - 0.5) * 18;
      p[i * 3 + 2] = -Math.random() * 14 + 2;
    }
    return p;
  }, [count]);
  useFrame((_, delta) => {
    ref.current.rotation.y += delta * 0.015;
    ref.current.rotation.x += delta * 0.004;
  });
  return (
    <points ref={ref}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[positions, 3]} />
      </bufferGeometry>
      <pointsMaterial
        size={0.035}
        color="#bfd4ff"
        transparent
        opacity={0.75}
        sizeAttenuation
        depthWrite={false}
        blending={THREE.AdditiveBlending}
      />
    </points>
  );
}

const COINS = [
  { position: [-5.6, 2.2, -2.5], scale: 1.1, speed: 0.6, phase: 0 },
  { position: [-3.4, -2.4, -1.5], scale: 0.8, speed: 0.8, phase: 1.3 },
  { position: [-1.2, 3.1, -4.5], scale: 0.7, speed: 0.7, phase: 2.1 },
  { position: [1.4, -3.0, -3], scale: 0.9, speed: 0.55, phase: 3.4 },
  { position: [6.2, 2.8, -4], scale: 1.0, speed: 0.65, phase: 4.2 },
  { position: [6.8, -2.2, -2.2], scale: 0.75, speed: 0.9, phase: 5.0 },
  { position: [-7.5, -0.4, -5], scale: 1.2, speed: 0.5, phase: 0.7 },
  { position: [3.0, 3.6, -6], scale: 0.85, speed: 0.75, phase: 2.8 },
];

function Scene() {
  return (
    <>
      <fog attach="fog" args={['#060a18', 7, 22]} />
      <ambientLight intensity={0.35} />
      <directionalLight position={[5, 6, 5]} intensity={1.4} color="#fff3dc" />
      <directionalLight position={[-6, -2, 3]} intensity={0.6} color="#7fb2ff" />
      <StudioEnvironment />
      <CameraRig />
      <Particles />
      {COINS.map((c, i) => (
        <Coin key={i} {...c} />
      ))}
      <BankCard />
      <GlowOrb position={[-4.5, 1.2, -3.5]} color="#3ee6c4" size={0.14} speed={0.4} />
      <GlowOrb position={[4.8, -1.8, -2.5]} color="#a77bff" size={0.12} speed={0.5} />
      <GlowOrb position={[0.5, 2.6, -5]} color="#f5c26b" size={0.1} speed={0.35} />
    </>
  );
}

export default function Background3D() {
  useEffect(() => {
    const onMove = (e) => {
      mouse.x = (e.clientX / window.innerWidth) * 2 - 1;
      mouse.y = -((e.clientY / window.innerHeight) * 2 - 1);
    };
    window.addEventListener('pointermove', onMove, { passive: true });
    return () => window.removeEventListener('pointermove', onMove);
  }, []);

  return (
    <div className="scene-bg" aria-hidden="true">
      <Canvas
        dpr={[1, 1.6]}
        camera={{ position: [0, 0, 8], fov: 50 }}
        gl={{ antialias: true, alpha: true, powerPreference: 'high-performance' }}
        frameloop={prefersReducedMotion ? 'demand' : 'always'}
      >
        <Scene />
      </Canvas>
      <div className="scene-vignette" />
    </div>
  );
}
