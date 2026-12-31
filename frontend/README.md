# GeoLEM3D — Frontend Web

MVP Web interativo construído em **React + TypeScript + Vite + Three.js** para visualização 3D e análise didática pelo método de **Bishop 3D Simplificado**.

## Como executar localmente

1. Instale as dependências:
   ```bash
   npm install
   ```
2. Inicie o servidor de desenvolvimento:
   ```bash
   npm run dev
   ```
O cálculo roda no navegador com o núcleo Python de `../backend` (Pyodide). O primeiro `npm run dev` ou `npm run build` baixa o NumPy.

Para usar a API FastAPI no lugar, inicie `uvicorn backend.api:app --reload --port 8000` na raiz do repositório e informe `http://localhost:8000` em **URL de API externa**.

## Build de produção

```bash
npm run build
npm run preview
```

## Recursos incluídos
- Cena 3D interativa (`OrbitControls`) com talude, camadas horizontais ou inclinadas, nível d'água/perfil piezométrico e superfície de ruptura (esférica/elipsoidal).
- Exibição opcional de colunas prismáticas coloridas por `m_alpha`, vetores de força (peso, normal e cisalhamento) e seleção por clique.
- Cálculo no navegador ou por API externa (`/analyze` e `/search`).
- Gráfico SVG de convergência de `FS` e tabela de iterações.
- Painel didático passo a passo com as equações de Bishop 3D e inspeção numérica da coluna selecionada.
- Salvar e abrir a análise em JSON (`src/analysis/file.ts`) e relatório para impressão ou PDF.
