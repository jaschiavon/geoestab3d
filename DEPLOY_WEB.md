# DEPLOY_WEB.md — Guia de Publicação na Web (Etapa 5)

Seguindo a decisão **D010**, o GEOEstab3D será publicado na web para que qualquer usuário acesse direto pelo navegador, sem instalar Python ou Node.js.

## 1. Arquitetura de publicação
* **Backend (API FastAPI):** Render (ou Railway), usando `Dockerfile` / `render.yaml` e `requirements.txt`.
* **Frontend (React + Vite + Three.js):** Vercel (ou Netlify), usando `vercel.json` e a variável de ambiente `VITE_API_URL`.

## 2. Subir o repositório no GitHub
1. Crie um repositório no GitHub (ex.: `geoestab3d`).
2. Organize a raiz com:
   * `backend/` (arquivos do Google Drive, usando o `api.py` `v0.3.1` com CORS).
   * `frontend/` (conteúdo extraído de `GEOEstab3D_Etapa4_Frontend.zip`).
   * Arquivos de deploy de `GEOEstab3D_Etapa5_Deploy.zip` (`requirements.txt`, `Dockerfile`, `render.yaml` na raiz; `vercel.json` e `.env.example` dentro de `frontend/`).
3. Em `frontend/src/api/client.ts`, garanta que a URL padrão leia a variável de ambiente do Vite:
   ```ts
   export const DEFAULT_API_BASE_URL =
     import.meta.env.VITE_API_URL ?? "http://localhost:8000";
   ```

## 3. Publicar o Backend no Render
1. Acesse [render.com](https://render.com) → **New → Web Service** e conecte ao repositório.
2. O Render detectará `render.yaml` ou `Dockerfile`:
   * **Build Command (caso não use Docker):** `pip install -r requirements.txt`
   * **Start Command:** `uvicorn backend.api:app --host 0.0.0.0 --port $PORT`
3. Após o deploy, teste `https://<seu-backend>.onrender.com/health` (deve retornar `{"status":"ok","version":"0.3.1"}`).

## 4. Publicar o Frontend na Vercel
1. Acesse [vercel.com](https://vercel.com) → **Add New → Project** e selecione o repositório.
2. Configure:
   * **Root Directory:** `frontend`
   * **Framework Preset:** `Vite`
   * **Environment Variable:** `VITE_API_URL = https://<seu-backend>.onrender.com`
3. Clique em **Deploy**.

## 5. Checklist de validação em produção
* Selo no topo do site mostra **`● API FastAPI conectada`** (verde, sem `converged_mock`).
* Caso seco padrão (`50×50`) retorna **`FS = 1.644087`**.
* `/search` (Grid Search) retorna candidatas e o botão **Aplicar** atualiza a cena 3D.
* Aba **Didático** exibe equações e valores reais da coluna clicada.
