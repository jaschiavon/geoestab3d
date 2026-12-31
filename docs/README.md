# GeoLEM3D

Software didático e modular de código aberto para análise de estabilidade de taludes em 3D pelo método de **Bishop 3D Simplificado** (critério de **Mohr-Coulomb**), com suporte a superfícies esféricas e elipsoidais, múltiplas camadas horizontais, poropressão, busca da superfície crítica (*Grid Search*) e visualização interativa em Three.js.

## Status do projeto
* **Etapa atual:** consulte `docs/ESTADO.md`.
* **Site:** `https://jaschiavon.github.io/geolem3d/`
* **Versão do backend:** `0.3.2` (núcleo em Python + NumPy; API FastAPI opcional).
* **Versão do frontend:** `0.5.0` (React + TypeScript + Vite + Three.js + Pyodide).
* **Licença:** MIT (`LICENSE`).

## Arquitetura de publicação (Decisões D012 e D014)
* **Site estático:** GitHub Pages (branch `gh-pages`).
* **Cálculo:** no navegador do usuário, com o núcleo Python de `backend/` via Pyodide. Não há servidor.
* **API REST FastAPI:** opcional, para uso local ou em servidor próprio.
* **Guia completo de publicação:** consulte `docs/DEPLOY_WEB.md`.

## Estrutura do repositório
* `backend/` — núcleo numérico e API (`__init__.py`, `models.py`, `geometry.py`, `solver.py`, `search.py`, `browser.py`, `api.py`)
* `frontend/` — aplicação web interativa (React + TypeScript + Vite + Three.js)
* `tests/` — suíte de testes automatizados (`pytest`)
* `docs/` — documentação oficial da pipeline e ensino:
  * `PIPELINE.md` — etapas, autonomia e ciclo de desenvolvimento
  * `ESTADO.md` — progresso atual, benchmarks e pendências
  * `DECISOES.md` — registro de decisões técnicas (D001–D016)
  * `DEPLOY_WEB.md` — guia passo a passo de publicação no GitHub Pages
  * `EXEMPLOS_ACADEMICOS.md` — 8 roteiros de aula com entradas completas e gabarito
* `requirements.txt`, `Dockerfile`, `render.yaml` — configuração opcional da API em servidor
* `LICENSE` — licença MIT

## Como executar localmente (opcional)
### Aplicação
Requer Node.js 20 ou mais recente.
```bash
cd frontend
npm install
npm run dev
```
Acesse `http://localhost:5173/geolem3d/`. O cálculo roda no navegador, sem instalar Python.

### Testes e API (requer Python 3.11 ou mais recente)
```bash
pip install -r requirements.txt pytest httpx
python -m pytest
uvicorn backend.api:app --reload --port 8000
```
Teste da API: `http://localhost:8000/health` → `{"status":"ok","version":"0.3.2"}`.

## Benchmarks oficiais (malha 50×50)
* **Seco (esfera):** `FS = 1.644087` | 6 iterações | 972 colunas | `1380.91 m³`
* **Poropressão (`ru = 0.20`):** `FS = 1.380155` | 6 iterações
* **Nível d'água (`z = 6.0 m`):** `FS = 1.728234` | 7 iterações
* **2 camadas (base argila mole):** `FS = 0.990223` | 4 iterações
* **Busca da superfície crítica (faixa do site, `16×16`):** `FS_crit = 1.521219` (`x0=0, z0=15, R=15`)
* **Elipsoide de Zhang (1988):** `FS = 2.173961` (referência: `2.122`)
* **Payload didático:** `rebuilt_fs = 1.644087` (`diff = 2.44e-15`)

## Como citar
> GeoLEM3D (2026). *Software didático open-source para análise de estabilidade de taludes em 3D pelo método de Bishop 3D Simplificado*. Licença MIT.
