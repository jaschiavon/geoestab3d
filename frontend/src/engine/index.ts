import type { AnalyzeRequest, AnalyzeResponse, SearchRequest, SearchResponse } from "../types/geolem";

type WorkerMessage =
  | { type: "ready" }
  | { type: "failed"; error: string }
  | { type: "done"; id: number; output: string };

interface Pending {
  resolve: (value: unknown) => void;
  reject: (reason: Error) => void;
}

let worker: Worker | null = null;
let nextId = 0;
const pending = new Map<number, Pending>();

function fail(message: string) {
  worker?.terminate();
  worker = null; // a próxima chamada tenta carregar de novo
  for (const p of pending.values()) p.reject(new Error(message));
  pending.clear();
}

function getWorker(): Worker {
  if (worker) return worker;
  const w = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
  w.onmessage = (e: MessageEvent<WorkerMessage>) => {
    const msg = e.data;
    if (msg.type === "failed") {
      fail(`Não foi possível carregar o motor de cálculo. Verifique a conexão e tente de novo. (${msg.error})`);
    } else if (msg.type === "done") {
      const p = pending.get(msg.id);
      pending.delete(msg.id);
      const out = JSON.parse(msg.output);
      if (out.error) p?.reject(new Error(out.error));
      else p?.resolve(out.result);
    }
  };
  w.onerror = (e) => fail(`Falha no motor de cálculo. (${e.message || "erro ao iniciar"})`);
  worker = w;
  return w;
}

function call<T>(kind: "analyze" | "search_auto", req: unknown): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const id = nextId++;
    pending.set(id, { resolve: resolve as (value: unknown) => void, reject });
    getWorker().postMessage({ id, kind, payload: JSON.stringify(req) });
  });
}

export const analyzeInBrowser = (req: AnalyzeRequest) => call<AnalyzeResponse>("analyze", req);
export const searchInBrowser = (req: SearchRequest) => call<SearchResponse>("search_auto", req);
