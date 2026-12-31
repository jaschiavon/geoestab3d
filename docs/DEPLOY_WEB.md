# DEPLOY_WEB.md — Guia de Publicação na Web

O GeoLEM3D é publicado no **GitHub Pages** e calcula no navegador de quem acessa (decisões **D012** e **D014**). Não há servidor para manter.

## 1. Como funciona
* O site estático carrega o Python (Pyodide) e o NumPy em um Web Worker.
* O núcleo usado é o mesmo de `backend/`, embutido no build. Depois de alterar um arquivo de `backend/`, publique o site de novo.
* O nome do repositório precisa ser igual ao `base` de `frontend/vite.config.ts` (`/geolem3d/`); se forem diferentes, o site abre em branco.

## 2. Publicar
**Automático:** cada alteração incorporada à `main` dispara o workflow `.github/workflows/deploy-pages.yml`, que gera o build e publica o site. Acompanhe na aba **Actions** do repositório.

**Manual (se a fila do GitHub Actions travar):** requer Node.js 20 ou mais recente e internet.
```bash
cd frontend
npm install
npm run build
npx gh-pages -d dist -r https://github.com/jaschiavon/geolem3d.git
```
Endereço: `https://jaschiavon.github.io/geolem3d/`. A atualização pode levar alguns minutos.

## 3. Checklist de validação
* O selo no topo mostra **`● Cálculo no navegador`** (verde).
* O caso seco padrão com malha `50×50` retorna **`FS = 1.6441`** (1.644087) e 972 colunas.
* **Buscar superfície crítica** lista as candidatas, e **Aplicar** atualiza a cena 3D.
* A aba **Didático** mostra os valores da coluna clicada.
* **Salvar análise** e **Abrir análise** mantêm o FS, e **Gerar relatório** abre a prévia de impressão.

## 4. Opcional: usar a API FastAPI
Para calcular em um servidor, informe a URL em **URL de API externa** no painel esquerdo, ou defina `VITE_API_URL` antes do build. Os arquivos `Dockerfile` e `render.yaml` continuam disponíveis para isso.
