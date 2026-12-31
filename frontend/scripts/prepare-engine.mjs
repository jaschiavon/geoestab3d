// Monta public/pyodide/ com o Python para navegador (Pyodide) e o NumPy.
// Tudo é servido pelo próprio site, sem depender de CDN externa.
import { createHash } from "node:crypto";
import { copyFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

// Se atualizar o Pyodide em package.json, escolha no PyPI o wheel do NumPy
// compatível com o novo Python/ABI e ajuste também src/engine/worker.ts.
const NUMPY = {
  file: "numpy-2.6.0-cp314-cp314-pyemscripten_2026_0_wasm32.whl",
  url: "https://files.pythonhosted.org/packages/03/bb/0b255999cbec85fd50dbfcbc231f2a4c2ad074e5684621e172ecb3740c42/numpy-2.6.0-cp314-cp314-pyemscripten_2026_0_wasm32.whl",
  sha256: "25d2d483a1f15de63ea4a840f2ba0995bcf6e752a51394d67d3460632022a7fc",
};
const CORE = ["pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"];

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const src = join(root, "node_modules", "pyodide");
const out = join(root, "public", "pyodide");
const sha256 = (buf) => createHash("sha256").update(buf).digest("hex");

mkdirSync(out, { recursive: true });
for (const file of CORE) copyFileSync(join(src, file), join(out, file));

const wheel = join(out, NUMPY.file);
if (!existsSync(wheel) || sha256(readFileSync(wheel)) !== NUMPY.sha256) {
  console.log(`Baixando ${NUMPY.file}...`);
  const res = await fetch(NUMPY.url);
  if (!res.ok) throw new Error(`Falha ao baixar o NumPy: HTTP ${res.status}`);
  const buf = Buffer.from(await res.arrayBuffer());
  if (sha256(buf) !== NUMPY.sha256) throw new Error("O wheel do NumPy não confere com o hash esperado.");
  writeFileSync(wheel, buf);
}
console.log("Motor de cálculo pronto em public/pyodide/.");
