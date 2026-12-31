# DEPLOY_WEB.md — Guia de Publicação na Web (Etapa 5)

Seguindo as decisões **D010** e **D012**, o GeoLEM3D será publicado na web para que qualquer usuário acesse direto pelo navegador, sem instalar Python ou Node.js.

## 1. Arquitetura de publicação
* **Backend (API FastAPI):** Render (ou Railway), usando `Dockerfile` / `render.yaml` e `requirements.txt`.
* **Frontend (React + Vite + Three.js):** GitHub Pages (branch `gh-pages`), usando a variável de ambiente `VITE_API_URL` no build.

## 2. Repositório no GitHub
1. Repositório: `jaschiavon/geolem3d`. O nome precisa ser igual ao `base` de `frontend/vite.config.ts` (`/geolem3d/`); se forem diferentes, o site abre em branco.
2. `frontend/src/api/client.ts` lê a URL da API da variável `VITE_API_URL` e usa `http://localhost:8000` quando ela não está definida.

## 3. Publicar o Backend no Render
1. Acesse [render.com](https://render.com) → **New → Web Service** e conecte ao repositório.
2. O Render detectará `render.yaml` ou `Dockerfile`:
   * **Build Command (caso não use Docker):** `pip install -r requirements.txt`
   * **Start Command:** `uvicorn backend.api:app --host 0.0.0.0 --port $PORT`
3. Após o deploy, teste `https://<seu-backend>.onrender.com/health` (deve retornar `{"status":"ok","version":"0.3.1"}`).

## 4. Publicar o Frontend no GitHub Pages
1. Gere o build com a URL do backend (sem barra no final):
   ```bash
   cd frontend
   npm install
   VITE_API_URL=https://<seu-backend>.onrender.com npm run build
   ```
   No PowerShell, defina antes `$env:VITE_API_URL="https://<seu-backend>.onrender.com"` e depois rode `npm run build`.
2. Publique a pasta `dist/` na branch `gh-pages`:
   ```bash
   npx gh-pages -d dist -r https://github.com/jaschiavon/geolem3d.git
   ```
3. Acesse `https://jaschiavon.github.io/geolem3d/`.

## 5. Checklist de validação em produção
* Selo no topo do site mostra **`● API FastAPI conectada`** (verde, sem `converged_mock`).
* Caso seco padrão (`50×50`) retorna **`FS = 1.644087`**.
* `/search` (Grid Search) retorna candidatas e o botão **Aplicar** atualiza a cena 3D.
* Aba **Didático** exibe equações e valores reais da coluna clicada.
