# GeoLEM3D

Software didático e modular de código aberto para análise de estabilidade de taludes em 3D pelo método de **Bishop 3D Simplificado** (critério de **Mohr-Coulomb**), com suporte a superfícies esféricas e elipsoidais, múltiplas camadas horizontais, poropressão, busca da superfície crítica (*Grid Search*) e visualização interativa em Three.js.

## Status do projeto
* **Etapa atual:** **Etapa 5 (`etapa-5`) — Publicação na Web em andamento** (documentação final, licença MIT e exemplos acadêmicos concluídos; aguardando deploy do backend no Render e validação ponta a ponta da URL pública).
* **Versão do backend:** `0.3.1` (FastAPI + NumPy + SciPy + `CORSMiddleware`).
* **Versão do frontend:** `0.4.0` (React + TypeScript + Vite + Three.js).
* **Licença:** MIT (`LICENSE`).

## Arquitetura de publicação (Decisões D010 e D012)
* **Backend (API REST FastAPI):** Render (usando `Dockerfile` / `render.yaml` e `requirements.txt`).
* **Frontend (Web App estático):** GitHub Pages (branch `gh-pages`, com `VITE_API_URL` apontando para o backend no build).
* **Guia completo de publicação:** consulte `docs/DEPLOY_WEB.md`.

## Estrutura do repositório
* `backend/` — núcleo numérico e API (`__init__.py`, `models.py`, `geometry.py`, `solver.py`, `search.py`, `api.py`)
* `frontend/` — aplicação web interativa (React + TypeScript + Vite + Three.js)
* `tests/` — suíte de testes automatizados (`pytest`)
* `docs/` — documentação oficial da pipeline e ensino:
  * `PIPELINE.md` — etapas, autonomia e ciclo de desenvolvimento
  * `ESTADO.md` — progresso atual, benchmarks e pendências
  * `DECISOES.md` — registro de decisões técnicas (D001–D013)
  * `DEPLOY_WEB.md` — guia passo a passo para deploy no Render e GitHub Pages
  * `EXEMPLOS_ACADEMICOS.md` — 6 roteiros didáticos com gabarito numérico
* `requirements.txt`, `Dockerfile`, `render.yaml` — configuração de backend em nuvem
* `LICENSE` — licença MIT

## Como executar localmente (opcional)
### Backend
```bash
pip install -r requirements.txt
uvicorn backend.api:app --reload --port 8000
```
Teste: `http://localhost:8000/health` → `{"status":"ok","version":"0.3.1"}`.

### Frontend
```bash
cd frontend
npm install
npm run dev
```
Acesse: `http://localhost:5173`. (Sem o backend ativo, o frontend entra automaticamente em modo demonstração local `converged_mock`.)

## Benchmarks oficiais (malha 50×50)
* **Seco (esfera):** `FS = 1.644087` | 6 iterações | 972 colunas | `1380.91 m³`
* **Poropressão (`ru = 0.20`):** `FS = 1.380155` | 6 iterações
* **Nível d'água (`z = 6.0 m`):** `FS = 0.953839` | 6 iterações
* **2 camadas (base argila mole):** `FS = 0.990223` | 4 iterações
* **Grid Search (`20×20`):** `FS_crit = 1.541109` (`x0=0.0, z0=16.0, R=15.0`)
* **Payload didático:** `rebuilt_fs = 1.644087` (`diff = 2.44e-15`)

## Como citar
> GeoLEM3D (2026). *Software didático open-source para análise de estabilidade de taludes em 3D pelo método de Bishop 3D Simplificado*. Licença MIT.
