# ESTADO.md — GeoLEM3D

* **Etapa atual:** **Etapa 9 em andamento** — camadas inclinadas. Subetapas 9.1 e 9.2 (núcleo, buscas, API e navegador) implementadas.
* **Última etapa concluída:** Etapa 8 (tag `etapa-8`); site `0.10.0` conferido em produção, inclusive a cena 3D.
* **Última atualização:** 2026-12-31
* **Versão:** frontend `0.10.0`, núcleo/API `0.7.0`.
* **Site:** `https://jaschiavon.github.io/geolem3d/`
* **Fonte oficial:** repositório GitHub `jaschiavon/geolem3d` (`D013`).

## O que está pronto
* **Núcleo Python (`backend/`):** Bishop 3D Simplificado (esfera e elipsoide), refino de borda, camadas, poropressão, busca da superfície crítica e payload didático.
* **Busca da superfície crítica (`D017`):** faixa proporcional ao talude, refino local, limites opcionais e avisos.
* **Rebaixamento rápido (`D018`):** níveis inicial e final, FS antes e depois lado a lado e busca na condição rebaixada. Nível d'água também por pontos `(x, cota)`.
* **Sismo e sobrecarga (`D020`, `D021`):** `kh` e carga uniforme em faixa da crista, no cálculo, nas buscas, no site, no arquivo e no relatório, combináveis com camadas e água. FS com e sem sismo lado a lado.
* **Camadas inclinadas (`D022`, `D023`):** topo de cada camada por pontos `(x, z)`, no cálculo, nas buscas e na API, combinável com água, sismo e sobrecarga. Ainda sem painel, cena 3D, arquivo e relatório.
* **Arquivo e relatório (`D019`, `D021`):** salvar e abrir a análise em JSON, com conferência do FS ao abrir, e relatório para impressão ou PDF.
* **Cálculo no navegador (`D014`):** `backend/browser.py` + Web Worker em `frontend/src/engine/`, com Pyodide e NumPy servidos pelo site. Sem servidor.
* **Frontend (`frontend/`):** React + TypeScript + Vite + Three.js. Erros de cálculo aparecem na tela; a simulação simplificada foi removida.
* **API FastAPI (`backend/api.py`):** opcional, para uso local ou em servidor próprio.
* **Roteiros e exemplos (`D015`):** 11 roteiros em `EXEMPLOS_ACADEMICOS.md`; o site carrega os exemplos pelo seletor.
* **Documentação:** `README.md`, `DEPLOY_WEB.md`, `EXEMPLOS_ACADEMICOS.md` e licença MIT.

## Validação (2026-12-31)
* `pytest`: 186 testes, incluindo a igualdade entre o cálculo do navegador e o da API e a conferência dos roteiros.
* Sem sismo nem sobrecarga: FS, iterações, valores por coluna e buscas dos 7 exemplos anteriores idênticos aos da versão 0.9.0.
* Camadas horizontais ou solo homogêneo: 74 casos (análises, buscas e valores por coluna) idênticos aos da `main` da Etapa 8.
* Camadas inclinadas, ACADS 1(c) e 1(d) (Giam e Donald, 1989): 2D `FS = 1.403` e `1.014` (Slide: `1.405` e `1.014`); busca 3D `FS = 1.523` e `1.097` (Slide3: `1.519` e `1.093`; Scoops3D e CLARA-W: `1.51` e `1.09`).
* Camadas inclinadas com água, `ru`, sismo e sobrecarga: diferença de até 0,04% em relação ao `xslope` 1.2.2 (2D, 18 combinações) e a uma integração numérica independente (3D, 6 casos).
* Sismo: Loukidis et al. (2003), 2D, `FS = 0.991` (seco) e `0.986` (`ru = 0,5`), contra `0.991` e `0.987` no Slide.
* Sismo e sobrecarga, com camadas e água: diferença de até 0,05% em relação ao `xslope` 1.2.2 (2D, 11 combinações).
* Sobrecarga: `Nc = 5,52` com `φ = 0`. Em 3D, integração numérica independente com diferença menor que 0,3%.
* Água externa (`D016`): talude todo submerso `FS = 2.396` (malha 160×160), contra `2.399` do cálculo equivalente com peso submerso.
* Rebaixamento total (2D, 3H:1V): `FS = 1.200`, contra `1.20` nos ábacos de Morgenstern (1963). Rebaixamento parcial: diferença de até 2%.
* Busca: ACADS 1(a), 3D `FS = 1.042` (Slide3: `1.045`) e 2D `FS = 0.985` (Slide: `0.987`). No talude padrão, `FS = 1.4896` (antes, `1.5212`).
* Tempo da busca no talude padrão: cerca de 4 s no Chrome. No Python local, 1,5 s (antes, 0,02 s, com 27 superfícies).
* Caso publicado: 2D `FS = 2.081` (Fredlund e Krahn, 1977: `2.080`); 3D `FS = 2.174` (Zhang, 1988: `2.122`).
* Chrome (build local, versão `0.10.0`): os 9 exemplos do seletor retornam o FS esperado; 8 análises salvas pela versão 0.9.0 abrem com o mesmo FS; combinação de rebaixamento, camadas, sismo e sobrecarga conferida na tela e no relatório.
* Arquivo JSON: 16 testes (`npm test`), com o relatório. Arquivos inválidos são recusados sem alterar a tela.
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
* Sismo: sem componente vertical, sem aumento de poropressão, sem perda de resistência e sem pressão hidrodinâmica da água externa.
* Camadas inclinadas: topos constantes em y e sem degraus verticais (falhas); dois pontos com o mesmo `x` são recusados.
* Sobrecarga: só na crista, uniforme e com comprimento ilimitado em y; não altera a poropressão.
* Busca da superfície crítica: o centro fica na cota da crista ou acima, e a cunha tem espessura mínima de `0,1·H`. Em solo com `φ' = 0`, o FS muda pouco com a profundidade; convém informar a cota mais baixa mínima (topo rochoso).

## Próximo passo
* Subetapas 9.3 e 9.4, em outro PR (site `0.11.0`): painel, cena 3D, arquivo JSON formato 3, relatório e roteiros 12 e 13. Gerar antes, com o código da tag `etapa-8`, as análises de teste da versão `0.10.0`.
