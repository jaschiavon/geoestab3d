import type {
  AnalyzeRequest,
  AnalyzeResponse,
  SearchRequest,
  SearchResponse,
} from "../types/geolem";

// Vazio = cálculo no navegador. Preencha para usar uma API FastAPI externa.
export const DEFAULT_API_BASE_URL: string = import.meta.env.VITE_API_URL || "";

function cleanUrl(baseUrl: string): string {
  return baseUrl.trim().replace(/\/+$/, "");
}

async function errorFrom(res: Response): Promise<Error> {
  const text = await res.text();
  try {
    const detail = JSON.parse(text).detail;
    if (typeof detail === "string") return new Error(detail);
  } catch {
    // resposta sem JSON
  }
  return new Error(text || `A API retornou HTTP ${res.status}.`);
}

async function post(url: string, body: unknown): Promise<Response> {
  let res: Response;
  try {
    res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error("Não foi possível conectar à API. Deixe a URL vazia para calcular no navegador.");
  }
  if (!res.ok) throw await errorFrom(res);
  return res;
}

export async function analyzeSlope(req: AnalyzeRequest, baseUrl: string): Promise<AnalyzeResponse> {
  return (await post(`${cleanUrl(baseUrl)}/analyze`, req)).json();
}

export async function searchCriticalSurface(req: SearchRequest, baseUrl: string): Promise<SearchResponse> {
  return (await post(`${cleanUrl(baseUrl)}/search/auto`, req)).json();
}
