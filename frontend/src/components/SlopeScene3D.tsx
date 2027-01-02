import React, { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { layerBands, layerTops, orderLayers, profileAt } from "../analysis/layers";
import { blockEdges, columnStep, surfaceMesh, wedgeExtent } from "../analysis/scene";
import { drawdownLine, planGeometry, slopeShape } from "../analysis/slope";
import type {
  BedrockParams,
  DidacticColumn,
  PorePressureParams,
  SceneVisibility,
  SlopeParams,
  SoilLayer,
  SurchargeParams,
  SurfaceParams,
  TensionCrackParams,
} from "../types/geolem";

interface SlopeScene3DProps {
  slope: SlopeParams;
  surface: SurfaceParams;
  layers: SoilLayer[];
  porePressure: PorePressureParams;
  kh: number | null;
  /** No sentido mais desfavorável, positivo para baixo. */
  kv: number;
  /** Ângulo do sismo em planta, da descida do talude para +y [graus]. */
  khAngle: number;
  /** Direção de deslizamento calculada, no mesmo sentido de ângulos; null = no sentido da descida. */
  directionDeg: number | null;
  surcharge: SurchargeParams | null;
  bedrock: BedrockParams | null;
  crack: TensionCrackParams | null;
  /** Cota do fundo da trinca de tração; null sem ela. */
  crackBottom: number | null;
  columns: DidacticColumn[];
  selectedColumnIndex: number | null;
  onSelectColumn: (index: number | null) => void;
  visibility: SceneVisibility;
  /** Recebe a função que gera um PNG da vista atual para o relatório; null sem WebGL. */
  captureRef: React.MutableRefObject<(() => string) | null>;
}

function colorFromMAlpha(mAlpha?: number): THREE.Color {
  if (mAlpha == null || !Number.isFinite(mAlpha)) {
    return new THREE.Color("#38bdf8");
  }
  const t = Math.max(0, Math.min(1, (mAlpha - 0.15) / 0.85));
  // Vermelho (crítico) -> Amarelo -> Verde-azulado (estável)
  const color = new THREE.Color();
  color.setHSL(t * 0.45, 0.78, 0.52);
  return color;
}

const BASE_FOV = 45;
const MIN_ASPECT = 1.1; // abaixo disso, abre o campo de visão para não cortar as laterais

function fitCamera(camera: THREE.PerspectiveCamera, width: number, height: number) {
  camera.aspect = width / height;
  const half = Math.tan((BASE_FOV * Math.PI) / 360) * Math.max(1, MIN_ASPECT / camera.aspect);
  camera.fov = (Math.atan(half) * 360) / Math.PI;
  camera.updateProjectionMatrix();
}

const CAPTURE_SIZE = [1600, 800] as const; // imagem do relatório (px)
const HALF_WIDTH = 14; // meia largura mínima do terreno desenhado (m)
const TOE_SIDE = 14; // patamares desenhados antes do pé e depois da crista (m), se a cunha couber neles
const CREST_SIDE = 16;
const LAYER_COLORS = ["#d6a45c", "#6366f1", "#84cc16", "#cbd5e1"]; // distintas das cores da legenda
const BEDROCK_COLOR = "#a8a29e";
const CRACK_COLOR = "#e879f9";
const DIRECTION_COLOR = "#ec4899"; // visível no fundo escuro da tela e no branco do relatório
const layerColor = (idx: number) => LAYER_COLORS[idx % LAYER_COLORS.length];
const PLAN_CELLS = [110, 72] as const; // divisões em x e em y do terreno com canto ou arco
const CAMERA_OFFSET = new THREE.Vector3(16, 21, 36);

export const SlopeScene3D: React.FC<SlopeScene3DProps> = ({
  slope,
  surface,
  layers,
  porePressure,
  kh,
  kv,
  khAngle,
  directionDeg,
  surcharge,
  bedrock,
  crack,
  crackBottom,
  columns,
  selectedColumnIndex,
  onSelectColumn,
  visibility,
  captureRef,
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const [noWebGL, setNoWebGL] = useState(false);
  const selectableMeshesRef = useRef<THREE.Mesh[]>([]);
  const sceneGroupRef = useRef<THREE.Group | null>(null);
  const onSelectRef = useRef(onSelectColumn);
  onSelectRef.current = onSelectColumn;
  const viewRef = useRef<{ camera: THREE.PerspectiveCamera; controls: OrbitControls } | null>(null);

  const { xToe, xCrest, zBase } = slopeShape(slope);
  const { plan } = slope;
  // No canto, o pé no eixo fica mais afastado da crista que na seção perpendicular à face
  const xToeAxis = planGeometry(plan, xCrest).line(xToe, 0) ?? xToe;
  const planWidth =
    plan?.shape === "arc" && plan.curvature === "convex"
      ? Math.min((plan.radius ?? 0) + xCrest - xToe + 2, 2.5 * HALF_WIDTH) // a pilha inteira, se couber
      : plan
        ? 1.2 * (xCrest - xToe)
        : 0;

  // O terreno e o enquadramento crescem quando a cunha é mais larga que o padrão.
  // Também cresce até a carga de comprimento finito, com um teto para não perder o talude de vista.
  const loadEdge =
    surcharge?.q && surcharge.length != null ? Math.abs(surcharge.y_center ?? 0) + surcharge.length / 2 + 1 : 0;
  const wedge = useMemo(() => wedgeExtent(columns), [columns]);
  const yHalfWidth = Math.max(HALF_WIDTH, planWidth, Math.min(loadEdge, 4 * HALF_WIDTH), wedge ? wedge.yMax + 0.5 : 0);
  // Quanto o terreno passa das bordas usuais para conter a cunha
  const [edgeLeft, edgeRight] = blockEdges(xToeAxis - TOE_SIDE, xCrest + CREST_SIDE, wedge);
  const extraLeft = xToeAxis - TOE_SIDE - edgeLeft;
  const extraRight = edgeRight - xCrest - CREST_SIDE;

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color("#0f172a");

    const width = container.clientWidth || 800;
    const height = container.clientHeight || 520;
    const camera = new THREE.PerspectiveCamera(BASE_FOV, 1, 0.1, 400);
    fitCamera(camera, width, height);

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true });
    } catch {
      // Sem WebGL só a cena 3D fica indisponível; o cálculo e os painéis continuam.
      setNoWebGL(true);
      return;
    }
    renderer.localClippingEnabled = true; // a superfície termina no fundo da trinca
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    viewRef.current = { camera, controls };

    // Lighting
    scene.add(new THREE.AmbientLight(0xffffff, 0.65));
    const dirLight = new THREE.DirectionalLight(0xffffff, 0.9);
    dirLight.position.set(25, 45, 30);
    scene.add(dirLight);
    const backLight = new THREE.DirectionalLight(0x93c5fd, 0.35);
    backLight.position.set(-20, 15, -25);
    scene.add(backLight);

    // Reference grid & axes (mapping geo X->X, Z->Y, Y->-Z)
    const gridHelper = new THREE.GridHelper(60, 30, 0x334155, 0x1e293b);
    gridHelper.position.set(xToeAxis + 5, zBase - 0.05, 0);
    scene.add(gridHelper);
    const axes = new THREE.AxesHelper(6);
    axes.position.set(xToeAxis - 14, zBase, 14);
    scene.add(axes);

    const dynamicGroup = new THREE.Group();
    scene.add(dynamicGroup);
    sceneGroupRef.current = dynamicGroup;

    // Click picking for columns
    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2();
    const handleClick = (event: MouseEvent) => {
      const rect = renderer.domElement.getBoundingClientRect();
      pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
      pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
      raycaster.setFromCamera(pointer, camera);
      const hits = raycaster.intersectObjects(selectableMeshesRef.current, false);
      if (hits.length > 0) {
        const { columnIndex, columnIndices } = hits[0].object.userData;
        const idx = columnIndices ? columnIndices[hits[0].instanceId ?? -1] : columnIndex;
        if (typeof idx === "number") {
          onSelectRef.current(idx);
        }
      }
    };
    renderer.domElement.addEventListener("click", handleClick);

    const handleResize = () => {
      if (!container) return;
      const w = container.clientWidth;
      const h = container.clientHeight;
      if (!w || !h) return;
      fitCamera(camera, w, h);
      renderer.setSize(w, h);
      renderer.render(scene, camera);
    };
    // observa o próprio contêiner: abrir ou fechar um painel também muda o tamanho
    const resizeObserver = new ResizeObserver(handleResize);
    resizeObserver.observe(container);

    // Fundo branco e tamanho fixo, para imprimir bem em qualquer tela. O desenho e a leitura ocorrem
    // na mesma tarefa, porque o navegador descarta o buffer do WebGL depois dela.
    captureRef.current = () => {
      const background = scene.background;
      const pixelRatio = renderer.getPixelRatio();
      scene.background = new THREE.Color("#ffffff");
      gridHelper.visible = false;
      renderer.setPixelRatio(1);
      renderer.setSize(CAPTURE_SIZE[0], CAPTURE_SIZE[1], false);
      fitCamera(camera, CAPTURE_SIZE[0], CAPTURE_SIZE[1]);
      renderer.render(scene, camera);
      const png = renderer.domElement.toDataURL("image/png");
      scene.background = background;
      gridHelper.visible = true;
      renderer.setPixelRatio(pixelRatio);
      const w = container.clientWidth || width;
      const h = container.clientHeight || height;
      fitCamera(camera, w, h);
      renderer.setSize(w, h);
      renderer.render(scene, camera);
      return png;
    };

    let animId = 0;
    const animate = () => {
      animId = requestAnimationFrame(animate);
      controls.update();
      renderer.render(scene, camera);
    };
    animate();

    return () => {
      cancelAnimationFrame(animId);
      resizeObserver.disconnect();
      renderer.domElement.removeEventListener("click", handleClick);
      controls.dispose();
      renderer.dispose();
      captureRef.current = null;
      viewRef.current = null;
    };
  }, [xToeAxis, zBase, captureRef]);

  useEffect(() => {
    if (!viewRef.current) return;
    const { camera, controls } = viewRef.current;
    // o alvo acompanha a posição do talude, e a distância cresce com o comprimento e a largura
    const { xCrest, zBase, height } = slopeShape(slope);
    const run = xCrest - xToeAxis;
    if (!Number.isFinite(run) || run <= 0) return;
    controls.target.set(xToeAxis + run / 2 + 1, zBase + height / 2, 0);
    controls.target.x += (extraRight - extraLeft) / 2;
    const scale = Math.max(yHalfWidth / HALF_WIDTH, (run + 30 + extraLeft + extraRight) / 40) * (slope.plan ? 1.25 : 1);
    camera.position.copy(CAMERA_OFFSET).multiplyScalar(scale).add(controls.target);
    controls.update();
  }, [slope, xToeAxis, yHalfWidth, extraLeft, extraRight]);

  useEffect(() => {
    const group = sceneGroupRef.current;
    if (!group) return;
    while (group.children.length > 0) {
      const child = group.children[0];
      group.remove(child);
      if (child instanceof THREE.InstancedMesh) child.dispose();
    }
    selectableMeshesRef.current = [];

    const terrain = slopeShape(slope);
    const { points, xToe, xCrest, zBase, zCrest } = terrain;
    const { section, line: planLine } = planGeometry(slope.plan, xCrest);
    const xLeft = Math.min(edgeLeft, points[0][0]);
    // no canto convexo, a crista recua com y; na pilha, mostra até o outro lado, se couber
    const crestSide = planLine(xCrest, yHalfWidth) ?? xCrest + 2 * (slope.plan?.radius ?? 0) + xCrest - xToe;
    const xRight = Math.max(
      edgeRight,
      points[points.length - 1][0],
      slope.plan ? Math.min(crestSide + 4, xCrest + 2.5 * yHalfWidth) : 0
    );
    /** Cota do limite inferior em x; -Infinity sem ele. */
    const rockLine: Array<[number, number]> | null = bedrock
      ? bedrock.top_profile?.length ? [...bedrock.top_profile].sort((a, b) => a[0] - b[0]) : [[xToe, bedrock.z_top ?? 0]]
      : null;
    const rockAt = (x: number) => (rockLine ? profileAt(x, rockLine) : -Infinity);
    const zBottom = Math.min(zBase - 6, wedge ? wedge.zMin - 1 : Infinity, ...(rockLine ?? []).map((p) => p[1] - 2));
    const ground = (x: number, y: number) => profileAt(section(x, y), points);

    /** Superfície z(x, y) em malha regular; `keep` descarta as células sem interesse. */
    const addGrid = (z: (x: number, y: number) => number, mat: THREE.Material, keep?: (x: number, y: number) => boolean) => {
      const [nx, ny] = PLAN_CELLS;
      const xs = Array.from({ length: nx + 1 }, (_, i) => xLeft + ((xRight - xLeft) * i) / nx);
      const ys = Array.from({ length: ny + 1 }, (_, j) => yHalfWidth * ((2 * j) / ny - 1));
      const vertices = xs.flatMap((x) => ys.flatMap((y) => [x, z(x, y), -y]));
      const index: number[] = [];
      for (let i = 0; i < nx; i++) {
        for (let j = 0; j < ny; j++) {
          if (keep && !keep((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2)) continue;
          const a = i * (ny + 1) + j;
          const b = a + ny + 1;
          index.push(a, b, a + 1, a + 1, b, b + 1);
        }
      }
      const geo = new THREE.BufferGeometry();
      geo.setAttribute("position", new THREE.Float32BufferAttribute(vertices, 3));
      geo.setIndex(index);
      geo.computeVertexNormals();
      const mesh = new THREE.Mesh(geo, mat);
      group.add(mesh);
      return mesh;
    };
    /** Terreno em um plano y constante, para as faces laterais. */
    const sideProfile = (y: number): Array<[number, number]> =>
      Array.from({ length: PLAN_CELLS[0] + 1 }, (_, i) => {
        const x = xLeft + ((xRight - xLeft) * i) / PLAN_CELLS[0];
        return [x, ground(x, y)];
      });

    // 1. Slope solid mesh (extruded in Three.js Z, representing geo Y)
    if (visibility.slope && slope.plan) {
      const mat = new THREE.MeshStandardMaterial({
        color: 0x64748b,
        transparent: true,
        opacity: 0.5,
        roughness: 0.85,
        side: THREE.DoubleSide,
      });
      addGrid(ground, mat);
      const lineMat = new THREE.LineBasicMaterial({ color: 0x94a3b8, transparent: true, opacity: 0.8 });
      const contourMat = new THREE.LineBasicMaterial({ color: 0x94a3b8, transparent: true, opacity: 0.35 });
      const addLine = (pts: THREE.Vector3[], material = lineMat) => {
        if (pts.length > 1) group.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), material));
      };
      // pé, crista e bermas, com a forma em planta, e curvas de nível entre eles, para mostrar o relevo
      const contours = points.slice(1).flatMap(([x2, z2], i) => {
        const [x1, z1] = points[i];
        const parts = z2 > z1 ? Math.max(1, Math.round((6 * (z2 - z1)) / (zCrest - zBase))) : 1;
        return Array.from({ length: parts - 1 }, (_, k) => {
          const t = (k + 1) / parts;
          return [x1 + t * (x2 - x1), z1 + t * (z2 - z1), contourMat] as const;
        });
      });
      for (const [s, z, material] of [...points.map(([x, z]) => [x, z, lineMat] as const), ...contours]) {
        if (slope.plan.shape === "arc") {
          const sign = slope.plan.curvature === "convex" ? 1 : -1;
          const radius = slope.plan.radius ?? 0;
          const r = radius - sign * (s - xCrest);
          const pts: THREE.Vector3[] = [];
          for (let k = 0; k <= 180 && r > 0; k++) {
            const a = (k / 90) * Math.PI;
            const [x, y] = [xCrest + sign * radius + r * Math.cos(a), r * Math.sin(a)];
            if (x >= xLeft && x <= xRight && Math.abs(y) <= yHalfWidth) pts.push(new THREE.Vector3(x, z + 0.08, -y));
            else {
              addLine(pts.splice(0), material);
            }
          }
          addLine(pts, material);
        } else {
          for (const side of [1, -1]) {
            const end = planLine(s, yHalfWidth) ?? s;
            const start = planLine(s, 0) ?? s;
            const limit = Math.min(Math.max(end, xLeft), xRight);
            const t = end === start ? 1 : (limit - start) / (end - start);
            addLine([
              new THREE.Vector3(start, z + 0.08, 0),
              new THREE.Vector3(limit, z + 0.08, -side * t * yHalfWidth),
            ], material);
          }
        }
      }
      // faces laterais e contorno do bloco
      for (const y of [yHalfWidth, -yHalfWidth]) {
        const top = sideProfile(y);
        const face = new THREE.Shape();
        face.moveTo(xLeft, zBottom);
        for (const [x, z] of top) face.lineTo(x, z);
        face.lineTo(xRight, zBottom);
        face.closePath();
        const sideMesh = new THREE.Mesh(new THREE.ShapeGeometry(face), mat);
        sideMesh.position.z = -y;
        group.add(sideMesh);
        addLine([...top, [xRight, zBottom], [xLeft, zBottom], top[0]].map(([x, z]) => new THREE.Vector3(x, z, -y)));
      }
    } else if (visibility.slope) {
      const shape = new THREE.Shape();
      shape.moveTo(xLeft, zBottom);
      shape.lineTo(xRight, zBottom);
      shape.lineTo(xRight, zCrest);
      for (const [x, z] of [...points].reverse()) shape.lineTo(x, z);
      shape.lineTo(xLeft, zBase);
      shape.closePath();

      const extrudeGeo = new THREE.ExtrudeGeometry(shape, {
        depth: yHalfWidth * 2,
        bevelEnabled: false,
      });
      extrudeGeo.translate(0, 0, -yHalfWidth);
      const slopeMat = new THREE.MeshStandardMaterial({
        color: 0x64748b,
        transparent: true,
        opacity: 0.28,
        roughness: 0.85,
        side: THREE.DoubleSide,
      });
      group.add(new THREE.Mesh(extrudeGeo, slopeMat));

      const edges = new THREE.EdgesGeometry(extrudeGeo);
      const line = new THREE.LineSegments(
        edges,
        new THREE.LineBasicMaterial({ color: 0x94a3b8, transparent: true, opacity: 0.5 })
      );
      group.add(line);
    }

    // 2. Camadas: faixas nas duas faces laterais e o topo de cada uma no interior do talude
    if (visibility.layers && layers.length > 0) {
      const addQuads = (quads: number[][], color: string, opacity: number) => {
        if (!quads.length) return;
        const geo = new THREE.BufferGeometry();
        geo.setAttribute("position", new THREE.Float32BufferAttribute(quads.flat(), 3));
        geo.setIndex(quads.flatMap((_, i) => [0, 2, 1, 1, 2, 3].map((k) => 4 * i + k)));
        const mat = new THREE.MeshBasicMaterial({
          color,
          transparent: true,
          opacity,
          side: THREE.DoubleSide,
          depthWrite: false,
        });
        group.add(new THREE.Mesh(geo, mat));
      };
      // as duas laterais são iguais, por simetria
      const sideSlope = slope.plan ? { profile: sideProfile(yHalfWidth) } : slope;
      const bands = layerBands(sideSlope, layers, xLeft, xRight, zBottom, rockLine);
      const ordered = orderLayers(layers);
      const side = yHalfWidth + 0.03; // fora do terreno, para as faces não se confundirem
      layers.forEach((_, idx) => {
        const own = bands.filter((b) => b.layer === idx);
        const color = layerColor(idx);
        for (const y of [side, -side]) {
          const face = own.map(({ x, top, bottom }) => [
            x[0], top[0], y, x[0], bottom[0], y, x[1], top[1], y, x[1], bottom[1], y,
          ]);
          addQuads(face, color, 0.3);
        }
        if (slope.plan) {
          if (idx === 0) return; // aflora em toda parte
          const top = (x: number) => layerTops(x, ordered)[idx];
          const mat = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.22, side: THREE.DoubleSide, depthWrite: false });
          addGrid((x, y) => Math.min(top(x), ground(x, y)), mat, (x, y) => top(x) < ground(x, y) - 1e-6 && top(x) > rockAt(x));
          return;
        }
        const tops = own
          .filter((b) => b.buried)
          .map(({ x, top }) => [
            x[0], top[0], yHalfWidth, x[0], top[0], -yHalfWidth, x[1], top[1], yHalfWidth, x[1], top[1], -yHalfWidth,
          ]);
        addQuads(tops, color, 0.22);
      });
    }

    // Limite inferior: plano no interior do talude e faixa até o fundo nas duas laterais
    if (visibility.layers && rockLine) {
      const top = (x: number, y: number) => Math.min(rockAt(x), ground(x, y));
      const mat = new THREE.MeshBasicMaterial({ color: BEDROCK_COLOR, transparent: true, opacity: 0.45, side: THREE.DoubleSide, depthWrite: false });
      addGrid(top, mat, (x, y) => rockAt(x) < ground(x, y) - 1e-6);
      const lineMat = new THREE.LineBasicMaterial({ color: BEDROCK_COLOR });
      for (const y of [yHalfWidth, -yHalfWidth]) {
        const xs = [
          ...sideProfile(y).map((p) => p[0]),
          ...[...points, ...rockLine].map((p) => p[0]).filter((x) => x > xLeft && x < xRight),
        ].sort((a, b) => a - b);
        const face = new THREE.Shape();
        face.moveTo(xLeft, zBottom);
        for (const x of xs) face.lineTo(x, top(x, y));
        face.lineTo(xRight, zBottom);
        face.closePath();
        const mesh = new THREE.Mesh(new THREE.ShapeGeometry(face), mat);
        mesh.position.z = -y - Math.sign(y) * 0.05; // fora do terreno e das camadas
        group.add(mesh);
        const edge = xs.map((x) => new THREE.Vector3(x, top(x, y), -y - Math.sign(y) * 0.06));
        group.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(edge), lineMat));
      }
    }

    // 3. Water table: faixas entre os pontos do perfil, prolongado na horizontal até as bordas
    if (visibility.waterTable) {
      const addWater = (points: Array<[number, number]>, opacity: number) => {
        if (slope.plan && points.length > 1) {
          // o nível acompanha a forma em planta, como no núcleo
          const mat = new THREE.MeshBasicMaterial({ color: 0x0ea5e9, transparent: true, opacity, side: THREE.DoubleSide, depthWrite: false });
          addGrid((x, y) => profileAt(section(x, y), points) + 0.03, mat).renderOrder = -1;
          return;
        }
        const sorted = [...points].sort((a, b) => a[0] - b[0]);
        const line: Array<[number, number]> = [
          [Math.min(xLeft, sorted[0][0]), sorted[0][1]],
          ...sorted,
          [Math.max(xRight, sorted[sorted.length - 1][0]), sorted[sorted.length - 1][1]],
        ];
        // 3 cm acima da cota, para não se confundir com a face do talude
        const vertices = line.flatMap(([x, z]) => [x, z + 0.03, yHalfWidth, x, z + 0.03, -yHalfWidth]);
        const index = line.slice(1).flatMap((_, i) => [0, 2, 1, 1, 2, 3].map((k) => 2 * i + k));
        const geo = new THREE.BufferGeometry();
        geo.setAttribute("position", new THREE.Float32BufferAttribute(vertices, 3));
        geo.setIndex(index);
        const mat = new THREE.MeshBasicMaterial({
          color: 0x0ea5e9,
          transparent: true,
          opacity,
          side: THREE.DoubleSide,
          depthWrite: false,
        });
        const mesh = new THREE.Mesh(geo, mat);
        mesh.renderOrder = -1; // antes do terreno, que esconderia a água no interior do talude
        group.add(mesh);
      };

      const { mode, z_water: z0, z_drawdown: z1, water_profile: profile } = porePressure;
      if (mode === "piezometric" && profile?.length) {
        addWater(profile, 0.3);
      } else if (mode === "piezometric" && z0 != null) {
        addWater([[xToe, z0]], 0.3);
      } else if (mode === "drawdown" && z0 != null && z1 != null && z1 <= z0) {
        addWater(drawdownLine(terrain, z0, z1), 0.4);
        addWater([[xToe, z0]], 0.12); // nível inicial, como referência
      } else if (mode === "drawdown_staged" && z0 != null && z1 != null) {
        addWater([[xToe, z1]], 0.4);
        addWater([[xToe, z0]], 0.12);
      }
    }

    // Sobrecarga (faixa e setas para baixo) e sentido do sismo
    if (visibility.loads && surcharge && surcharge.q > 0) {
      const x1 = Math.max(surcharge.x_start, xCrest);
      const x2 = Math.min(surcharge.x_end, xRight);
      const yCenter = surcharge.y_center ?? 0;
      const half = surcharge.length != null ? surcharge.length / 2 : Infinity;
      const y1 = Math.max(yCenter - half, -yHalfWidth);
      const y2 = Math.min(yCenter + half, yHalfWidth);
      if (x2 > x1 && y2 > y1) {
        const height = 1.4;
        const box = new THREE.BoxGeometry(x2 - x1, height, y2 - y1);
        const mat = new THREE.MeshBasicMaterial({ color: 0xf97316, transparent: true, opacity: 0.18, depthWrite: false });
        const mesh = new THREE.Mesh(box, mat);
        mesh.position.set((x1 + x2) / 2, zCrest + height / 2 + 0.03, -(y1 + y2) / 2); // y do modelo = -z da cena
        group.add(mesh);
        const nx = Math.min(8, Math.max(1, Math.round((x2 - x1) / 1.5)));
        const ny = surcharge.length == null ? 7 : Math.min(7, Math.max(1, Math.round((y2 - y1) / 2)));
        for (let i = 0; i < nx; i++) {
          for (let j = 0; j < ny; j++) {
            const origin = new THREE.Vector3(
              x1 + ((i + 0.5) * (x2 - x1)) / nx,
              zCrest + height,
              -(y1 + ((j + 0.5) * (y2 - y1)) / ny)
            );
            group.add(new THREE.ArrowHelper(new THREE.Vector3(0, -1, 0), origin, height, 0xf97316, 0.35, 0.2));
          }
        }
      }
    }
    if (visibility.loads && (kh || kv)) {
      const origin = new THREE.Vector3(xCrest, zCrest + 3.5, 0);
      const length = 5 * Math.hypot(kh ?? 0, kv) / Math.max(kh ?? 0, Math.abs(kv));
      const angle = (khAngle * Math.PI) / 180;
      const direction = new THREE.Vector3(-(kh ?? 0) * Math.cos(angle), -kv, -(kh ?? 0) * Math.sin(angle)).normalize();
      group.add(new THREE.ArrowHelper(direction, origin, length, 0xc084fc, 1, 0.6));
    }
    const slide = ((directionDeg ?? 0) * Math.PI) / 180;
    if (visibility.forceVectors && directionDeg != null) {
      // parte do meio da face, pouco acima do terreno
      const x = (xToe + xCrest) / 2;
      const origin = new THREE.Vector3(x, ground(x, surface.y0) + 1.5, -surface.y0);
      const direction = new THREE.Vector3(-Math.cos(slide), 0, -Math.sin(slide));
      group.add(new THREE.ArrowHelper(direction, origin, Math.max(6, 0.8 * (zCrest - zBase)), DIRECTION_COLOR, 1.3, 0.8));
    }

    // 4. Failure surface (sphere / ellipsoid wireframe)
    if (visibility.surface) {
      const rx = surface.type === "sphere" ? surface.radius ?? 15 : surface.rx ?? 15;
      const ry = surface.type === "sphere" ? surface.radius ?? 15 : surface.ry ?? 15;
      const rz = surface.type === "sphere" ? surface.radius ?? 15 : surface.rz ?? 15;
      const center = surface.type === "ellipsoid" ? surface.center_length ?? 0 : 0;
      let sphereGeo: THREE.BufferGeometry;
      // Geo (x, y, z) -> Three.js (x, z, -y)
      if (center > 0) {
        const { vertices, index } = surfaceMesh(rx, ry, rz, center);
        sphereGeo = new THREE.BufferGeometry();
        sphereGeo.setAttribute("position", new THREE.Float32BufferAttribute(vertices.flatMap(([x, y, z]) => [x, z, -y]), 3));
        sphereGeo.setIndex(index);
        sphereGeo.computeVertexNormals();
      } else {
        sphereGeo = new THREE.SphereGeometry(1, 28, 20, 0, Math.PI * 2, Math.PI * 0.45, Math.PI * 0.55);
        sphereGeo.scale(rx, rz, ry);
      }
      if (rockLine) {
        // a superfície acompanha o limite inferior onde passaria abaixo dele
        const position = sphereGeo.getAttribute("position");
        for (let i = 0; i < position.count; i++) {
          const rock = rockAt(position.getX(i) + surface.x0) - surface.z0;
          if (position.getY(i) < rock) position.setY(i, rock);
        }
      }
      const surfMat = new THREE.MeshStandardMaterial({
        color: 0xf43f5e,
        wireframe: true,
        transparent: true,
        opacity: 0.45,
        clippingPlanes: crackBottom != null ? [new THREE.Plane(new THREE.Vector3(0, -1, 0), crackBottom)] : [],
      });
      const surfMesh = new THREE.Mesh(sphereGeo, surfMat);
      surfMesh.position.set(surface.x0, surface.z0, -surface.y0);
      group.add(surfMesh);

      // Parede da trinca: curva de nível da superfície na cota do fundo, onde há terreno acima dela
      const k2 = crackBottom != null ? 1 - ((surface.z0 - crackBottom) / rz) ** 2 : 0;
      if (crack && crackBottom != null && k2 > 0) {
        const n = 240;
        const ring = Array.from({ length: n + 1 }, (_, i) => {
          const a = (2 * Math.PI * i) / n;
          // com trecho central, as duas metades da curva se afastam, ligadas por trechos retos
          const offset = ry * Math.sqrt(k2) * Math.sin(a) + (Math.sign(Math.round(1e6 * Math.sin(a))) * center) / 2;
          const [x, y] = [surface.x0 + rx * Math.sqrt(k2) * Math.cos(a), surface.y0 + offset];
          return { x, y, height: Math.max(0, ground(x, y) - crackBottom) };
        });
        const addWall = (from: number, to: number, color: string | number, opacity: number) => {
          const geo = new THREE.BufferGeometry();
          geo.setAttribute(
            "position",
            new THREE.Float32BufferAttribute(ring.flatMap(({ x, y, height }) => [x, crackBottom + from * height, -y, x, crackBottom + to * height, -y]), 3)
          );
          geo.setIndex(
            ring.slice(1).flatMap((p, i) => (p.height > 0 || ring[i].height > 0 ? [0, 2, 1, 1, 2, 3].map((v) => 2 * i + v) : []))
          );
          const mat = new THREE.MeshBasicMaterial({ color, transparent: true, opacity, side: THREE.DoubleSide, depthWrite: false });
          const wall = new THREE.Mesh(geo, mat);
          wall.renderOrder = -1; // antes do terreno, que a esconderia
          group.add(wall);
        };
        const level = Math.min(1, Math.max(0, crack.water));
        if (level < 1) addWall(level, 1, CRACK_COLOR, 0.7);
        if (level > 0) addWall(0, level, 0x0ea5e9, 0.8);
      }
    }

    // 5. Discretized columns + force vectors
    if (columns.length > 0) {
      const sampleStep = columnStep(columns.length);
      const arrowStep = 8 * Math.max(1, Math.ceil(columns.length / 450));
      // todas em uma só malha, para a cena continuar leve; a selecionada fica à parte
      const drawn = visibility.columns
        ? columns.map((_, i) => i).filter((i) => i % sampleStep === 0 && i !== selectedColumnIndex)
        : [];
      const instances = new THREE.InstancedMesh(
        new THREE.BoxGeometry(1, 1, 1),
        new THREE.MeshStandardMaterial({ transparent: true, opacity: 0.62, roughness: 0.45 }),
        drawn.length
      );
      const matrix = new THREE.Matrix4();
      const maxWeight = Math.max(...columns.map((c) => c.weight || 1), 1);

      const boxOf = (col: DidacticColumn) => {
        const h = col.height ?? 1.0;
        const side = Math.sqrt(col.area_plan ?? 1.0);
        const base = col.z_base ?? (col.z_top ?? zBase) - h;
        return { h, base, sideX: Math.max((col.dx ?? side) * 0.88, 0.25), sideY: Math.max((col.dy ?? side) * 0.88, 0.25) };
      };
      drawn.forEach((idx, k) => {
        const col = columns[idx];
        const { h, base, sideX, sideY } = boxOf(col);
        matrix.makeScale(sideX, Math.max(h, 0.1), sideY).setPosition(col.x, base + h / 2, -col.y);
        instances.setMatrixAt(k, matrix);
        instances.setColorAt(k, colorFromMAlpha(col.m_alpha));
      });
      if (drawn.length) {
        instances.userData = { columnIndices: drawn };
        instances.renderOrder = -0.5; // antes do terreno transparente, que as esconderia na vista de lado
        group.add(instances);
        selectableMeshesRef.current.push(instances);
      }

      // as setas ficam na base das colunas, que as esconderiam
      const addForce = (arrow: THREE.ArrowHelper) => {
        for (const part of [arrow.line, arrow.cone]) {
          (part.material as THREE.Material).depthTest = false;
          (part.material as THREE.Material).transparent = true; // desenhadas depois das colunas
          part.renderOrder = 1;
        }
        group.add(arrow);
      };

      columns.forEach((col, idx) => {
        const { h, base: colBase, sideX, sideY } = boxOf(col);
        const isSelected = idx === selectedColumnIndex;

        if (visibility.columns && isSelected) {
          const boxGeo = new THREE.BoxGeometry(sideX, Math.max(h, 0.1), sideY);
          const mat = new THREE.MeshStandardMaterial({
            color: 0xfacc15,
            transparent: true,
            opacity: 0.96,
            depthTest: false, // visível mesmo entre as outras
            roughness: 0.45,
          });
          const mesh = new THREE.Mesh(boxGeo, mat);
          mesh.position.set(col.x, colBase + h / 2, -col.y);
          mesh.userData = { columnIndex: idx };
          mesh.renderOrder = 0.5;
          group.add(mesh);
          selectableMeshesRef.current.push(mesh);
        }

        // Force vectors (weight + resisting shear) on sparse grid or selected column
        if (visibility.forceVectors && (isSelected || idx % arrowStep === 0)) {
          const origin = new THREE.Vector3(col.x, colBase + 0.15, -col.y);
          const wLen = 0.8 + 2.4 * ((col.weight || 0) / maxWeight);
          const weightArrow = new THREE.ArrowHelper(
            new THREE.Vector3(0, -1, 0),
            origin,
            wLen,
            0x38bdf8,
            0.35,
            0.2
          );
          addForce(weightArrow);

          // tangente à base, no sentido oposto ao do deslizamento
          const ax = ((col.alpha_slide_deg ?? col.alpha_x_deg ?? 0) * Math.PI) / 180;
          const a = col.alpha_slide_deg != null ? slide : 0;
          const tangentDir = new THREE.Vector3(Math.cos(ax) * Math.cos(a), Math.sin(ax), Math.cos(ax) * Math.sin(a));
          const shearArrow = new THREE.ArrowHelper(
            tangentDir,
            origin,
            Math.max(wLen * 0.75, 0.7),
            0x10b981,
            0.32,
            0.18
          );
          addForce(shearArrow);
        }
      });
    }
  }, [slope, surface, layers, porePressure, kh, kv, khAngle, directionDeg, surcharge, bedrock, crack, crackBottom, columns, selectedColumnIndex, visibility, xToeAxis, yHalfWidth, wedge, edgeLeft, edgeRight]);

  if (noWebGL) {
    return (
      <div className="scene-wrapper">
        <div className="scene-unavailable" role="status">
          <strong>Cena 3D indisponível</strong>
          <p>
            Este navegador está sem WebGL (aceleração gráfica). O cálculo e os resultados continuam funcionando.
          </p>
          <p>Para ver a cena, ative a aceleração de hardware nas configurações do navegador ou use outro navegador.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="scene-wrapper">
      <div ref={containerRef} className="scene-canvas" />
      <div className="scene-legend">
        <span><i style={{ background: "#38bdf8" }} /> Peso (W)</span>
        <span><i style={{ background: "#10b981" }} /> Resistência</span>
        <span><i style={{ background: "#f43f5e" }} /> Superfície</span>
        {porePressure.mode.startsWith("drawdown") && (
          <span><i style={{ background: "#0ea5e9" }} /> Água (faixa clara: nível inicial)</span>
        )}
        {visibility.layers &&
          orderLayers(layers)
            .slice(0, LAYER_COLORS.length)
            .map((l, i) => <span key={i}><i style={{ background: layerColor(i) }} /> {l.name}</span>)}
        {visibility.layers && bedrock && <span><i style={{ background: BEDROCK_COLOR }} /> Limite inferior</span>}
        {visibility.surface && crack && (
          <span><i style={{ background: CRACK_COLOR }} /> Trinca de tração{crack.water > 0 && " (azul: água)"}</span>
        )}
        {visibility.loads && surcharge && <span><i style={{ background: "#f97316" }} /> Sobrecarga</span>}
        {visibility.loads && (!!kh || !!kv) && <span><i style={{ background: "#c084fc" }} /> Sentido do sismo</span>}
        {visibility.forceVectors && directionDeg != null && <span><i style={{ background: DIRECTION_COLOR }} /> Direção de deslizamento</span>}
        <span><i style={{ background: "#facc15" }} /> Coluna selecionada</span>
        <span className="legend-hint">
          {visibility.columns && columnStep(columns.length) > 1 && `Cena com uma a cada ${columnStep(columns.length)} colunas; o cálculo usa todas. `}
          Clique em uma coluna para inspecionar
        </span>
      </div>
    </div>
  );
};
