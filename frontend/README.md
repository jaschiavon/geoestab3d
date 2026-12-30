# GEOEstab3D — Frontend Web (Etapa 4)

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
3. (Opcional) Inicie a API FastAPI do backend (com CORS habilitado):
   ```bash
   uvicorn backend.api:app --reload --port 8000
   ```
   > Caso a API não esteja ativa, o frontend alterna automaticamente para **modo demonstração (simulação local)** para permitir explorar a cena 3D, colunas, vetores e painel didático imediatamente.

## Build de produção

```bash
npm run build
npm run preview
```

## Recursos incluídos
- Cena 3D interativa (`OrbitControls`) com talude, camadas horizontais, nível d'água/perfil piezométrico e superfície de ruptura (esférica/elipsoidal).
- Exibição opcional de colunas prismáticas coloridas por `m_alpha`, vetores de força (peso, normal e cisalhamento) e seleção por clique.
- Integração com `/health`, `/analyze` e `/search` (Grid Search).
- Gráfico SVG de convergência de `FS` e tabela de iterações.
- Painel didático passo a passo com as equações de Bishop 3D e inspeção numérica da coluna selecionada.
