# ESTADO.md — GeoLEM3D

* **Etapa atual:** **Etapa 5 (`etapa-5`) concluída** — site publicado, com cálculo no navegador.
* **Última atualização:** 2026-12-30
* **Versão:** frontend `0.5.0`, núcleo/API `0.3.1`.
* **Site:** `https://jaschiavon.github.io/geolem3d/`
* **Fonte oficial:** repositório GitHub `jaschiavon/geolem3d` (`D013`).

## O que está pronto
* **Núcleo Python (`backend/`):** Bishop 3D Simplificado (esfera e elipsoide), refino de borda, camadas, poropressão, Grid Search e payload didático.
* **Cálculo no navegador (`D014`):** `backend/browser.py` + Web Worker em `frontend/src/engine/`, com Pyodide e NumPy servidos pelo site. Sem servidor.
* **Frontend (`frontend/`):** React + TypeScript + Vite + Three.js. Erros de cálculo aparecem na tela; a simulação simplificada foi removida.
* **API FastAPI (`backend/api.py`):** opcional, para uso local ou em servidor próprio.
* **Documentação:** `README.md`, `DEPLOY_WEB.md`, `EXEMPLOS_ACADEMICOS.md` e licença MIT.

## Validação (2026-12-30)
* `pytest`: 43 testes, incluindo a igualdade entre o cálculo do navegador e o da API.
* Site em produção: caso seco `50×50` com `FS = 1.6441` e 972 colunas; Grid Search funcionando.
* Chrome (build local): `Aplicar` superfície, aba Didático e mensagens de erro.

## Limitações conhecidas
* Em janelas estreitas (testado com cerca de 620 px), os painéis laterais comprimem a cena 3D.
* Sem WebGL, a cena 3D não aparece; o cálculo continua.
* `EXEMPLOS_ACADEMICOS.md` não traz todos os parâmetros de entrada (ex.: centro e raio da esfera e propriedades das camadas).

## Próximo passo
* Abrir uma sessão nova e definir com o usuário o escopo da próxima etapa.
