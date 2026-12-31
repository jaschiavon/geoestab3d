# ESTADO.md — GeoLEM3D

* **Etapa atual:** **Etapa 7 implementada** — 7.1 (busca adaptável ao talude), 7.2 (rebaixamento rápido) e 7.3 (arquivo JSON e relatório).
* **Última atualização:** 2026-12-31
* **Versão:** frontend `0.9.0`, núcleo/API `0.5.0`.
* **Site:** `https://jaschiavon.github.io/geolem3d/`
* **Fonte oficial:** repositório GitHub `jaschiavon/geolem3d` (`D013`).

## O que está pronto
* **Núcleo Python (`backend/`):** Bishop 3D Simplificado (esfera e elipsoide), refino de borda, camadas, poropressão, busca da superfície crítica e payload didático.
* **Busca da superfície crítica (`D017`):** faixa proporcional ao talude, refino local, limites opcionais e avisos.
* **Rebaixamento rápido (`D018`):** níveis inicial e final, FS antes e depois lado a lado e busca na condição rebaixada. Nível d'água também por pontos `(x, cota)`.
* **Arquivo e relatório (`D019`):** salvar e abrir a análise em JSON, com conferência do FS ao abrir, e relatório para impressão ou PDF.
* **Cálculo no navegador (`D014`):** `backend/browser.py` + Web Worker em `frontend/src/engine/`, com Pyodide e NumPy servidos pelo site. Sem servidor.
* **Frontend (`frontend/`):** React + TypeScript + Vite + Three.js. Erros de cálculo aparecem na tela; a simulação simplificada foi removida.
* **API FastAPI (`backend/api.py`):** opcional, para uso local ou em servidor próprio.
* **Roteiros e exemplos (`D015`):** 9 roteiros em `EXEMPLOS_ACADEMICOS.md`; o site carrega os exemplos pelo seletor.
* **Documentação:** `README.md`, `DEPLOY_WEB.md`, `EXEMPLOS_ACADEMICOS.md` e licença MIT.

## Validação (2026-12-31)
* `pytest`: 111 testes, incluindo a igualdade entre o cálculo do navegador e o da API e a conferência dos roteiros.
* Água externa (`D016`): talude todo submerso `FS = 2.396` (malha 160×160), contra `2.399` do cálculo equivalente com peso submerso.
* Rebaixamento total (2D, 3H:1V): `FS = 1.200`, contra `1.20` nos ábacos de Morgenstern (1963). Rebaixamento parcial: diferença de até 2%.
* Busca: ACADS 1(a), 3D `FS = 1.042` (Slide3: `1.045`) e 2D `FS = 0.985` (Slide: `0.987`). No talude padrão, `FS = 1.4896` (antes, `1.5212`).
* Tempo da busca no talude padrão: cerca de 4 s no Chrome. No Python local, 1,5 s (antes, 0,02 s, com 27 superfícies).
* Caso publicado: 2D `FS = 2.081` (Fredlund e Krahn, 1977: `2.080`); 3D `FS = 2.174` (Zhang, 1988: `2.122`).
* Chrome (build local): os 7 exemplos do seletor retornam o FS esperado.
* Arquivo JSON: 12 testes (`npm test`). No Chrome (build local), os 7 exemplos do seletor mantêm o FS depois de salvar e abrir; arquivos inválidos são recusados sem alterar a tela.
* Relatório: PDF em A4 conferido com rebaixamento, camadas, nível d'água por pontos e busca; prévia conferida em 380 px e sem WebGL.
* Layout conferido em 380, 620, 768, 1024 e 1366 px e sem WebGL.
* Site em produção (versão `0.6.0`): caso seco `50×50` com `FS = 1.6441` e 972 colunas.
* Chrome (build local): `Aplicar` superfície, aba Didático e mensagens de erro.

## Limitações conhecidas
* Abaixo de 768 px, o painel aberto cobre a cena 3D; o uso completo é recomendado a partir dessa largura.
* Sem WebGL, a cena 3D não aparece; o cálculo continua.
* Arquivo JSON: não guarda o resultado da busca nem os valores por coluna; a busca precisa ser refeita.
* Água acima do terreno: tratada como água parada (hidrostática).
* Rebaixamento rápido: tensões efetivas, sem dissipação de poropressão e com nível inicial horizontal. Não inclui análise não drenada em estágios.
* Busca da superfície crítica: o centro fica na cota da crista ou acima, e a cunha tem espessura mínima de `0,1·H`. Em solo com `φ' = 0`, o FS muda pouco com a profundidade; convém informar a cota mais baixa mínima (topo rochoso).

## Próximo passo
* Definir com o usuário o escopo da próxima etapa.
