# ESTADO.md — GEOEstab3D

* **Etapa atual:** **Etapa 5 (`etapa-5`) em execução** — documentação final, licença MIT e exemplos acadêmicos prontos; aguardando apenas o deploy externo (GitHub → Render + Vercel) e a validação ponta a ponta da URL pública.
* **Última atualização:** 2026-12-30
* **Versão/Tag:** `etapa-5` (em fechamento)
* **Fonte oficial da documentação:** `GEOEstab3D/docs/` no Google Drive (Decisões `D008` e `D009`).
* **Plataformas selecionadas (D010):** **Render** (Backend FastAPI) + **Vercel** (Frontend Vite/React/Three.js).

## O que está pronto
* Estrutura da Etapa 0 (`etapa-0`), núcleo da Etapa 1 (`etapa-1`), robustez/API da Etapa 2 (`etapa-2`), recursos avançados da Etapa 3 (`etapa-3`) e MVP Web da Etapa 4 (`etapa-4`) preservados e integrados.
* **Backend (`GEOEstab3D/backend/`, `v0.3.1`):**
  * `models.py`, `geometry.py`, `solver.py`, `search.py` e `api.py` (com `CORSMiddleware` habilitado).
  * Suíte validada no Colab (`33 passed in 8.96s` — 30 testes únicos + 3 duplicados de `test_api (1).py`).
* **Frontend MVP Web (`GEOEstab3D_Etapa4_Frontend.zip`, `v0.4.0`):**
  * Validado localmente em `http://localhost:5173/` (modo demonstração local `converged_mock`).
* **Artefatos de Deploy (`GEOEstab3D_Etapa5_Deploy.zip`):**
  * `requirements.txt`, `Dockerfile`, `render.yaml`, `vercel.json`, `.env.example` e guia `DEPLOY_WEB.md`.
* **Documentação final e ensino (Etapa 5):**
  * `EXEMPLOS_ACADEMICOS.md` — 6 roteiros didáticos com gabarito dos benchmarks validados.
  * `LICENSE` — licença MIT formalizada (conforme `D004`).
  * `.gitignore` — pronto para repositório GitHub.
  * `README.md` — atualizado com arquitetura web, benchmarks e formato de citação acadêmica.

## Pendências externas (ação do usuário)
1. Criar o repositório no GitHub e subir os arquivos (`backend/`, `frontend/`, `GEOEstab3D_Etapa5_Deploy.zip`, `LICENSE`, `.gitignore`, `README.md`).
2. Publicar o backend no **Render** seguindo `DEPLOY_WEB.md` e validar `/health` (`{"status":"ok","version":"0.3.1"}`).
3. Publicar o frontend na **Vercel** com `VITE_API_URL` apontando para o backend no Render.
4. Confirmar no navegador: selo verde **`● API FastAPI conectada`**, caso seco `50×50` retornando **`FS = 1.644087`**, `/search` aplicando a superfície crítica e aba **Didático** com valores reais.

## Próximo passo
* Assim que o usuário retornar a URL pública e a confirmação da validação em produção, registrar a URL no `ESTADO.md` e encerrar oficialmente a **Etapa 5 (`etapa-5`)**.
