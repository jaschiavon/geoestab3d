/// <reference lib="webworker" />
// Roda o núcleo Python (../../../backend) no navegador, fora da thread da interface.
import directionPy from "../../../backend/direction.py?raw";
import drawdownPy from "../../../backend/drawdown.py?raw";
import geometryPy from "../../../backend/geometry.py?raw";
import initPy from "../../../backend/__init__.py?raw";
import browserPy from "../../../backend/browser.py?raw";
import modelsPy from "../../../backend/models.py?raw";
import searchPy from "../../../backend/search.py?raw";
import solverPy from "../../../backend/solver.py?raw";
import spencerPy from "../../../backend/spencer.py?raw";
import type { PyodideInterface } from "pyodide";

const NUMPY_WHEEL = "numpy-2.6.0-cp314-cp314-pyemscripten_2026_0_wasm32.whl";
const SOURCES: Record<string, string> = {
  "__init__.py": initPy,
  "browser.py": browserPy,
  "direction.py": directionPy,
  "drawdown.py": drawdownPy,
  "geometry.py": geometryPy,
  "models.py": modelsPy,
  "search.py": searchPy,
  "solver.py": solverPy,
  "spencer.py": spencerPy,
};

type RunJson = (kind: string, payload: string) => string;

async function boot(): Promise<RunJson> {
  const base = new URL(`${import.meta.env.BASE_URL}pyodide/`, self.location.origin).href;
  const { loadPyodide } = await import(/* @vite-ignore */ `${base}pyodide.mjs`);
  const py: PyodideInterface = await loadPyodide({ indexURL: base });
  await py.loadPackage(base + NUMPY_WHEEL);
  py.FS.mkdirTree("/app/backend");
  for (const [name, code] of Object.entries(SOURCES)) {
    py.FS.writeFile(`/app/backend/${name}`, code);
  }
  py.runPython("import sys; sys.path.insert(0, '/app')");
  return py.pyimport("backend.browser").run_json as RunJson;
}

const ready = boot();
ready.then(
  () => self.postMessage({ type: "ready" }),
  (err) => self.postMessage({ type: "failed", error: String(err) })
);

self.onmessage = async (e: MessageEvent<{ id: number; kind: string; payload: string }>) => {
  const { id, kind, payload } = e.data;
  try {
    const run = await ready;
    self.postMessage({ type: "done", id, output: run(kind, payload) });
  } catch (err) {
    self.postMessage({ type: "done", id, output: JSON.stringify({ error: String(err) }) });
  }
};
