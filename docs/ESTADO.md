# ESTADO.md — GeoLEM3D

* **Etapa atual:** **Etapa 6 (`etapa-6`) concluída** — roteiros acadêmicos, seletor de exemplos e layout para telas menores.
* **Última atualização:** 2026-12-30
* **Versão:** frontend `0.6.0`, núcleo/API `0.3.2`.
* **Site:** `https://jaschiavon.github.io/geolem3d/`
* **Fonte oficial:** repositório GitHub `jaschiavon/geolem3d` (`D013`).

## O que está pronto
* **Núcleo Python (`backend/`):** Bishop 3D Simplificado (esfera e elipsoide), refino de borda, camadas, poropressão, Grid Search e payload didático.
* **Cálculo no navegador (`D014`):** `backend/browser.py` + Web Worker em `frontend/src/engine/`, com Pyodide e NumPy servidos pelo site. Sem servidor.
* **Frontend (`frontend/`):** React + TypeScript + Vite + Three.js. Erros de cálculo aparecem na tela; a simulação simplificada foi removida.
* **API FastAPI (`backend/api.py`):** opcional, para uso local ou em servidor próprio.
* **Roteiros e exemplos (`D015`):** 8 roteiros em `EXEMPLOS_ACADEMICOS.md`; o site carrega os exemplos pelo seletor.
* **Documentação:** `README.md`, `DEPLOY_WEB.md`, `EXEMPLOS_ACADEMICOS.md` e licença MIT.

## Validação (2026-12-30)
* `pytest`: 64 testes, incluindo a igualdade entre o cálculo do navegador e o da API e a conferência dos roteiros.
* Água externa (`D016`): talude todo submerso `FS = 2.396` (malha 160×160), contra `2.399` do cálculo equivalente com peso submerso.
* Caso publicado: 2D `FS = 2.081` (Fredlund e Krahn, 1977: `2.080`); 3D `FS = 2.174` (Zhang, 1988: `2.122`).
* Chrome (build local): os 6 exemplos do seletor retornam o FS esperado.
* Layout conferido em 380, 620, 768, 1024 e 1366 px e sem WebGL.
* Site em produção: caso seco `50×50` com `FS = 1.6441` e 972 colunas; Grid Search funcionando.
* Chrome (build local): `Aplicar` superfície, aba Didático e mensagens de erro.

## Limitações conhecidas
* Abaixo de 768 px, o painel aberto cobre a cena 3D; o uso completo é recomendado a partir dessa largura.
* Sem WebGL, a cena 3D não aparece; o cálculo continua.
* Água acima do terreno: tratada como água parada (hidrostática). O rebaixamento rápido exige `water_profile`, disponível só no núcleo e na API.
* A busca da superfície crítica usa uma faixa fixa de centros e raios, pensada para o talude padrão de 10 m.

## Próximo passo
* Abrir uma sessão nova e definir com o usuário o escopo da próxima etapa.
