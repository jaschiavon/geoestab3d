# ESTADO.md — GeoLEM3D

* **Etapa atual:** **Etapa 21** — trecho central plano na ruptura larga. As 21.1 a 21.3 foram incorporadas (PR #37); as 21.4 e 21.5 (site e roteiro) estão implementadas, e falta incorporar o PR.
* **Última etapa concluída:** Etapa 20 (PRs #35 e #36, tag `etapa-20` no commit `c53d51f`); site `0.23.0` conferido em produção pelo usuário.
* **Última atualização:** 2027-01-02
* **Versão:** frontend `0.24.0`, núcleo/API `0.20.0`.
* **Site:** `https://jaschiavon.github.io/geolem3d/`
* **Fonte oficial:** repositório GitHub `jaschiavon/geolem3d` (`D013`).

## O que está pronto
* **Núcleo Python (`backend/`):** Bishop 3D Simplificado (esfera e elipsoide), refino de borda, camadas, poropressão, busca da superfície crítica e payload didático.
* **Busca da superfície crítica (`D017`):** faixa proporcional ao talude, refino local, limites opcionais e avisos.
* **Rebaixamento rápido (`D018`):** níveis inicial e final, FS antes e depois lado a lado e busca na condição rebaixada. Nível d'água também por pontos `(x, cota)`.
* **Sismo e sobrecarga (`D020`, `D021`):** `kh` e carga uniforme em faixa da crista, no cálculo, nas buscas, no site, no arquivo e no relatório, combináveis com camadas e água. FS com e sem sismo lado a lado.
* **Camadas inclinadas (`D022`, `D023`, `D024`):** topo de cada camada por pontos `(x, z)`, no cálculo, nas buscas, na API, no painel, na cena 3D, no arquivo e no relatório, combinável com água, sismo e sobrecarga.
* **Sobrecarga retangular (`D025`, `D026`):** comprimento e posição em y, no cálculo, nas buscas, na API, no painel, na cena 3D, no arquivo e no relatório. A busca pode testar as proporções `ry/rx` de 0,5, 1, 1,5, 2 e 4.
* **Face por pontos (`D027`, `D029`):** bermas e várias inclinações, no cálculo, nas buscas, na API, no painel, na cena 3D, no arquivo e no relatório.
* **Rebaixamento em três estágios (`D028`, `D029`):** resistência não drenada por solo ou camada, no cálculo, nas buscas, na API, no painel, no arquivo e no relatório, com FS de cada estágio e valores por coluna.
* **Canto e arco em planta (`D030`, `D031`):** convexos e côncavos, no cálculo, nas buscas, na API, no painel, na cena 3D, no arquivo e no relatório, com comparação com o talude reto.
* **Massas separadas (`D032`):** a parte da superfície que volta a passar sob o terreno, à frente do pé, não entra no cálculo nem nas buscas.
* **Sismo vertical e `kh` crítico (`D033`, `D034`):** no cálculo, nas buscas, na API, no painel, na cena 3D, no arquivo e no relatório. O site calcula o `kv` nos dois sentidos e adota o menor FS.
* **Braço de momento (`D035`):** o FS 3D vem do equilíbrio de momentos em torno do eixo de rotação, e não da soma das forças.
* **Camada fraca ou topo rochoso (`D037`, `D038`):** limite inferior horizontal ou por pontos, no cálculo, nas buscas, na API, no painel, na cena 3D, no arquivo e no relatório.
* **Trinca de tração (`D039` a `D041`):** vertical, seca ou com água, com profundidade informada ou calculada, no cálculo, nas buscas, na API, no painel, na cena 3D, no arquivo e no relatório.
* **Direção de deslizamento (`D042` a `D044`):** sismo em qualquer direção em planta e direção única de deslizamento, no cálculo, nas buscas, na API, no painel, na cena 3D, no arquivo e no relatório, com comparação com o sismo no sentido da descida.
* **Método de Spencer (`D045` a `D047`):** equilíbrio de forças e de momentos, como opção ao de Bishop, no cálculo, nas buscas, na API, no painel, no arquivo e no relatório, com os dois FS lado a lado.
* **`kh` crítico por Spencer (`D048` a `D050`):** segue o método escolhido, no cálculo, na busca, na API, no painel, no arquivo e no relatório, com o valor de Bishop da mesma superfície ao lado.
* **Busca em talude íngreme (`D052`, `D053`):** refino entre as superfícies que vão do pé à crista, e malha mais fina na busca do `kh` crítico.
* **Largura máxima da ruptura (`D056`, `D057`):** na busca do FS e do `kh` crítico, no cálculo, na API, no painel, no arquivo e no relatório.
* **Trecho central na ruptura larga (`D058` a `D062`):** no cálculo, na busca com largura máxima, na API, no painel, na aba **Didático**, na cena 3D, no arquivo e no relatório.
* **Arquivo e relatório (`D019`, `D021`, `D024`, `D029`, `D031`, `D034`, `D038`, `D041`, `D044`, `D047`, `D050`, `D057`, `D062`):** salvar e abrir a análise em JSON, com conferência do FS ao abrir, e relatório para impressão ou PDF.
* **Cálculo no navegador (`D014`):** `backend/browser.py` + Web Worker em `frontend/src/engine/`, com Pyodide e NumPy servidos pelo site. Sem servidor.
* **Frontend (`frontend/`):** React + TypeScript + Vite + Three.js. Erros de cálculo aparecem na tela; a simulação simplificada foi removida.
* **API FastAPI (`backend/api.py`):** opcional, para uso local ou em servidor próprio.
* **Roteiros e exemplos (`D015`):** 26 roteiros em `EXEMPLOS_ACADEMICOS.md`; o site carrega os exemplos pelo seletor.
* **Documentação:** `README.md`, `DEPLOY_WEB.md`, `EXEMPLOS_ACADEMICOS.md` e licença MIT.

## Validação (2027-01-02)
* **Os FS 3D desta lista já incluem o braço de momento (`D035`)**, exceto os das linhas que comparam versões ou registram conferências de versões anteriores.
* Braço de momento: esfera em argila, `FS = 1.402` (solução exata: `1.402`); talude de 60° com elipsoide, `1.250` (analítica: `1.25`) e `1.260` (SLOPE3D: `1.262`). Sem o braço, as 77 análises salvas pelas versões 0.9.0 a 0.14.0 dão o FS do arquivo, salvo as afetadas pelas `D023` e `D032`.
* Camada fraca: Fredlund e Krahn (1977), 2D, `1.377`, `1.118` e `1.237`, contra `1.377`, `1.124` e `1.248`; Lam e Fredlund (1993), 3D, `1.606` e `1.511`, contra `1.607` e `1.511`. Integração independente em 3D (10 casos), até 0,4%; Spencer, em 2D, com limite de até 15°, até 2%.
* Trinca de tração: ACADS 1(b), 2D, com busca, `1.593` com a trinca cheia, contra `1.596` (Slide); `1.659` com ela seca (ver a ressalva da `D040`). `xslope` 1.2.2, em 2D (9 casos), até 0,01%. Integração independente em 3D (11 casos), até 0,04%.
* Busca em talude íngreme (`D053`): em 100 casos de 30° a 80°, com e sem sismo, o valor da busca ficou até 0,003 acima do mínimo conhecido no `kh` crítico e até 0,6% no FS, salvo um caso (1,4%, a 80°, com FS de 0,55). Antes, até 0,028 e 6,5%. Michalowski e Martel (2011), 3D, com a largura fixada: FS de `1.42`, contra `1.42`.
* Largura máxima (`D056`): Michalowski e Martel (2011), 3D, com sismo, `1.425`, contra `1.42`; ábacos de 45° a 75°, até 5% entre 1,5 e 3·H, −11% com 1·H e +7% com 5·H. Otimização à parte em 24 casos, de −0,7% a +1,3%. Sem a opção, buscas e análises dos 22 exemplos do seletor idênticas às da tag `etapa-19`.
* Trecho central (`D060`): ábacos de Michalowski e Martel (2011), 45° a 75°, até 2% com 3 a 5·H (antes, até 7%); Michalowski e Drescher (2009), talude vertical, `φ = 0` e 10·H, até 2%. Otimização à parte em 8 casos, até 1,2%. Soma das pontas com o caso 2D em 7 combinações, por Bishop e Spencer, até 0,3%. Entre a malha da busca e a de 400 × 400, até 0,3%.
* Sem trecho central: 23 análises, 45 buscas do FS e 16 do `kh` crítico idênticas às da tag `etapa-20`, com valores por coluna.
* Método de Spencer (`D046`): Fredlund e Krahn (1977), 2D, `2.072`, `1.757` e `1.827`, contra `2.073`, `1.761` e `1.830`; com camada fraca, `1.380`, `1.122` e `1.242`, contra `1.373`, `1.118` e `1.245`. Talbingo (ACADS 2(b)), 2D, `2.279`, contra `2.292`. Zhang (1988), 3D, `2.146`, contra `2.122`. `xslope` 1.2.2, em 2D (10 casos), até 0,15%. Integração independente em 3D (10 casos), até 0,4%.
* `kh` crítico por Spencer (`D049`): Loukidis et al. (2003), 2D, `0.431` (seco) e `0.132` (`ru = 0,5`), contra `0.432` e `0.132`. Integração independente em 3D (8 casos), até 0,001 em `kh`. Em 856 superfícies aleatórias, as 844 aceitas dão FS = 1; as demais são recusadas, com o motivo.
* Sem Spencer no `kh` crítico: 152 análises, com valores por coluna, e 16 buscas (FS e `kh`) idênticas às da tag `etapa-17`.
* Sem `method`: 57 análises, com valores por coluna, e 10 buscas idênticas às da tag `etapa-16`.
* Direção de deslizamento (`D043`): Wan et al. (2018), Exemplo 1, 8 superfícies até 0,2%; Exemplo 4, com `Ry` deduzido, `F/F0` até 2% e direção até 3,2°. Integração independente em 3D (9 casos), FS até 0,3% e direção até 0,1°.
* Sem sismo oblíquo: 123 análises, com valores por coluna, e 18 buscas idênticas às da tag `etapa-15`.
* Sem trinca: 108 análises, com valores por coluna, e 17 buscas idênticas às da tag `etapa-14`.
* Sem limite inferior: 77 análises, com valores por coluna, e 16 buscas idênticas às da 14.1.
* `pytest`: 796 testes, incluindo a igualdade entre o cálculo do navegador e o da API e a conferência dos roteiros.
* Rebaixamento em três estágios: USACE (Bishop, 2D), `FS = 1.43`, contra `1.44`; Pilarcitos, com busca, `1.04`, contra `1.05`. `xslope` 1.2.2, em 2D (8 casos), até 0,15%; integração numérica independente, em 3D (8 casos), até 0,4%.
* Massas separadas: círculos pelo pé em talude de 60°, 2D, com diferença de até 0,2% em relação a um cálculo independente.
* `kv`: integração numérica independente, em 3D (10 casos, com água, `ru`, sobrecarga e camadas), até 0,3%; equivalência com `γ(1+kv)` e `kh/(1+kv)`; Sahoo e Shukla (2019), 2D, com `kv` para baixo, até 3% acima do publicado.
* `kh` crítico: Loukidis et al. (2003), 2D, `0.426` (seco) e `0.127` (`ru = 0,5`), contra `0.432` e `0.132` (Spencer).
* Comparação com a tag `etapa-12`, sem `kv`: as análises dos arquivos salvos e dos exemplos são idênticas, com valores por coluna. Das 81 buscas em taludes de 20° a 80°, mudam as que saem pelo pé, com FS menor ou igual (`D032`).
* Canto e arco em planta: cone de Huang et al. (2002), `FS = 2.081`, contra `2.099` no Slide3; integração numérica independente (9 casos), até 0,24%.
* Sem forma em planta: 100 análises, com valores por coluna, e 14 buscas idênticas às da tag `etapa-11`.
* Sem face por pontos nem três estágios: 64 análises, com valores por coluna, e 12 buscas idênticas às da tag `etapa-10`.
* Sobrecarga retangular, Cheng et al. (2015), L/B de 1 a 10: diferença de até 2,7% em relação ao FLAC3D. Integração numérica independente, com carga centrada e descentrada, sismo, camadas e água (16 casos): até 0,16%.
* Sem comprimento em y: 32 análises, com valores por coluna, e 64 buscas idênticas às da tag `etapa-9`.
* Sem sismo nem sobrecarga: FS, iterações, valores por coluna e buscas dos 7 exemplos anteriores idênticos aos da versão 0.9.0.
* Camadas horizontais ou solo homogêneo: 74 casos (análises, buscas e valores por coluna) idênticos aos da `main` da Etapa 8.
* Camadas inclinadas, ACADS 1(c) e 1(d) (Giam e Donald, 1989): 2D `FS = 1.403` e `1.014` (Slide: `1.405` e `1.014`); busca 3D `FS = 1.515` e `1.092` (Slide3: `1.519` e `1.093`; Scoops3D e CLARA-W: `1.51` e `1.09`).
* Camadas inclinadas com água, `ru`, sismo e sobrecarga: diferença de até 0,04% em relação ao `xslope` 1.2.2 (2D, 18 combinações) e a uma integração numérica independente (3D, 6 casos).
* Sismo: Loukidis et al. (2003), 2D, `FS = 0.991` (seco) e `0.986` (`ru = 0,5`), contra `0.991` e `0.987` no Slide.
* Sismo e sobrecarga, com camadas e água: diferença de até 0,05% em relação ao `xslope` 1.2.2 (2D, 11 combinações).
* Sobrecarga: `Nc = 5,52` com `φ = 0`. Em 3D, integração numérica independente com diferença menor que 0,3%.
* Água externa (`D016`): talude todo submerso `FS = 2.352` (malha 160×160), contra `2.355` do cálculo equivalente com peso submerso.
* Rebaixamento total (2D, 3H:1V): `FS = 1.200`, contra `1.20` nos ábacos de Morgenstern (1963). Rebaixamento parcial: diferença de até 2%.
* Busca: ACADS 1(a), 3D `FS = 1.040` (Slide3: `1.045`) e 2D `FS = 0.985` (Slide: `0.987`). No talude padrão, `FS = 1.4693`.
* Tempo da busca no talude padrão: cerca de 7 s no Chrome, na versão `0.22.0`.
* Caso publicado: 2D `FS = 2.081` (Fredlund e Krahn, 1977: `2.080`); 3D `FS = 2.156` (Zhang, 1988: `2.122`).
* Chrome (build local, versão `0.24.0`): os 24 exemplos do seletor retornam o FS esperado. Conferidos no Exemplo 26: busca com 50 m (cerca de 18 s), **Aplicar**, aba **Didático**, salvar e abrir, relatório em PDF, e a cena na vista inicial, de lado, de frente e com trinca, com a cunha dentro do terreno. Tabelas dentro do painel e layout sem rolagem lateral em 380, 768, 1024 e 1366 px.
* Chrome (build local, versão `0.23.1`): tabela da busca dentro do painel, com o botão **Aplicar** inteiro, em 380, 768, 1024 e 1366 px, com elipsoide por Bishop e por Spencer (Exemplo 25) e com sismo oblíquo e largura máxima (Exemplo 21).
* Chrome (build local, versão `0.23.0`): os 23 exemplos do seletor retornam o FS esperado, e as 14 análises da versão 0.22.0 abrem com os mesmos valores. Conferidos: busca com largura de 15, 30 e 75 m no Exemplo 25 (6 a 9 s), com carga de comprimento finito no Exemplo 14 (35 s), **Aplicar**, salvar e abrir, relatório, e a cena do Exemplo 1 e do 25 com 15, 30 e 75 m, na vista inicial, de lado e de frente, com a cunha dentro do terreno. Layout sem rolagem lateral de 380 a 1366 px.
* Chrome (build local, versão `0.22.0`): os 22 exemplos do seletor retornam o FS esperado, e as 14 análises da versão 0.20.0 abrem com os mesmos valores. Tempo das buscas: cerca de 7 s no Exemplo 1 (antes, 4 s) e no 24, e 21 s no 23. Conferidos: **Aplicar** com a malha de 160 × 114, salvar e abrir, relatório, e a cena dos Exemplos 1, 23 e 24, na vista inicial e de lado, com a cunha dentro do terreno. Layout sem rolagem lateral de 380 a 1366 px.
* Chrome (build local, versão `0.21.1`): cena dos Exemplos 1, 17, 18 e 23 conferida na vista inicial e de lado, com a cunha dentro do terreno; seleção de coluna, malha de 300 × 300 e imagem do relatório conferidas.
* Chrome (build local, versão `0.21.0`): os 21 exemplos do seletor retornam o FS esperado. As 14 análises da versão 0.20.0 abrem com o mesmo FS; as duas com Spencer e `kh` crítico mostram o aviso da mudança. Conferidos: `kh` crítico pelos dois métodos e com `kv`, busca do `kh` crítico (cerca de 19 s no Exemplo 23), **Aplicar**, mensagem de falta de solução, salvar e abrir, e relatório em PDF. Layout sem rolagem lateral de 380 a 1366 px.
* Chrome (build local, versão `0.20.0`): os 20 exemplos do seletor retornam o FS esperado. As 14 análises da versão 0.19.0 abrem com o mesmo FS. Conferidos: os dois métodos, busca com Spencer (cerca de 7 s no Exemplo 1 e 28 s no 22), **Aplicar**, aba **Didático**, `kh` crítico, mensagens de combinação recusada e de falta de solução, salvar e abrir, e relatório em PDF. Layout sem rolagem lateral de 380 a 1366 px.
* Chromium (build local, versão `0.19.0`): os 19 exemplos do seletor retornam o FS esperado. As 14 análises da versão 0.18.0 abrem com o mesmo FS. Conferidos: sismo oblíquo para os dois lados, carga descentrada com a direção calculada, `kh` crítico, busca oblíqua (cerca de 13 s), **Aplicar**, aba **Didático**, mensagem de combinação recusada, salvar e abrir, e relatório em PDF. Layout sem rolagem lateral de 380 a 1366 px.
* Chrome (build local, versão `0.18.0`): os 18 exemplos do seletor retornam o FS esperado. As 14 análises da versão 0.17.0 abrem com o mesmo FS. Conferidos: trinca seca, com água, com profundidade calculada e informada, arco em planta, mensagem de erro, busca com trinca (cerca de 16 s), **Aplicar**, aba **Didático**, salvar e abrir, e relatório. Layout sem rolagem lateral de 380 a 1366 px.
* Chrome (build local, versão `0.17.0`): os 17 exemplos do seletor retornam o FS esperado. As 14 análises da versão 0.16.0 abrem com o mesmo FS. Conferidos: limite horizontal e por pontos, arco em planta, busca com limite (cerca de 12 s), **Aplicar**, salvar e abrir, e relatório. Layout sem rolagem lateral de 380 a 1366 px.
* Chrome (build local, versão `0.16.0`): os 16 exemplos do seletor retornam o FS esperado. Conferidos a aba **Didático**, com o braço e os momentos, e o aviso ao abrir um arquivo da versão 0.14.0.
* Chrome (build local, versão `0.15.0`): os 16 exemplos do seletor retornam o FS esperado. Das 36 análises das versões 0.9.0, 0.13.0 e 0.14.0, 35 abrem com o mesmo FS; a outra, afetada pela `D032`, abre com o aviso esperado. Conferidos: `kv` nos dois sentidos, `kh` crítico, as duas buscas, **Aplicar**, salvar e abrir, e relatório. Layout sem rolagem lateral em 380 px.
* Chrome (build local, versão `0.14.0`): os 15 exemplos do seletor retornam o FS esperado. Conferidos: as quatro formas em planta, a busca com o talude reto, **Aplicar**, salvar e abrir, relatório, e canto combinado com camadas, rebaixamento e sobrecarga. Layout sem rolagem lateral em 380 px.
* Chrome (build local, versão `0.13.0`): os 14 exemplos do seletor retornam o FS esperado. Das 49 análises salvas pelas versões 0.9.0 a 0.12.0, 48 abrem com o mesmo FS; a outra, afetada pela `D023`, abre com o aviso esperado. Busca em três estágios em cerca de 14 s; troca do modo da face, mensagens de erro, salvar e abrir, e relatório conferidos.
* Chrome (build local, versão `0.12.0`): os 12 exemplos do seletor retornam o FS esperado. Das 35 análises salvas pelas versões 0.9.0, 0.10.0 e 0.11.0, 34 abrem com o mesmo FS; a outra, afetada pela `D023`, abre com o aviso esperado. Carga descentrada, busca com proporções, salvar e abrir, e relatório conferidos.
* Tempo da busca com as cinco proporções no caso de Cheng: 22 s no Chrome.
* Chrome (build local, versão `0.11.0`): os 11 exemplos do seletor retornam o FS esperado. As 8 análises da versão 0.9.0 e 12 das 13 da 0.10.0 abrem com o mesmo FS; a outra, afetada pela `D023`, abre com o aviso esperado. Troca de ordem das camadas, busca, salvar e abrir, e relatório conferidos com camadas inclinadas.
* Chrome (build local, versão `0.10.0`): os 9 exemplos do seletor retornam o FS esperado; 8 análises salvas pela versão 0.9.0 abrem com o mesmo FS; combinação de rebaixamento, camadas, sismo e sobrecarga conferida na tela e no relatório.
* Arquivo JSON, relatório e faixas das camadas na cena: 67 testes (`npm test`). Arquivos inválidos são recusados sem alterar a tela.
* Relatório: PDF em A4 conferido com rebaixamento, camadas, nível d'água por pontos e busca; prévia conferida em 380 px e sem WebGL.
* Layout conferido em 380, 620, 768, 1024 e 1366 px e sem WebGL.
* Site em produção (versão `0.6.0`): caso seco `50×50` com `FS = 1.6441` e 972 colunas.
* Chrome (build local): `Aplicar` superfície, aba Didático e mensagens de erro.

## Limitações conhecidas
* Abaixo de 768 px, o painel aberto cobre a cena 3D; o uso completo é recomendado a partir dessa largura.
* Sem WebGL, a cena 3D não aparece; o cálculo continua.
* Arquivo JSON: não guarda o resultado da busca nem os valores por coluna; a busca precisa ser refeita.
* Água acima do terreno: tratada como água parada (hidrostática).
* Rebaixamento rápido: tensões efetivas, sem dissipação de poropressão e com nível inicial horizontal. A análise não drenada em três estágios é um modo à parte (`D028`).
* Rebaixamento em três estágios: níveis horizontais antes e depois, sem sismo e com solo totalmente drenante ou não drenado. Exige FS de ao menos 1 com o nível inicial.
* Face por pontos: sem trechos verticais nem descidas.
* Canto e arco em planta: só superfícies centradas no eixo de simetria. A ruptura em um dos lados do canto não é analisada; para isso, a busca informa o FS do talude reto de mesma seção. Uma análise isolada, sem busca, não faz essa comparação, e o site avisa.
* Canto e arco em planta: camadas sem variação em y e sobrecarga sempre com comprimento em y.
* Água externa com malha grossa: em talude com berma, todo submerso, a diferença em relação ao cálculo equivalente foi de até 2,5% com malha 80×80 e de 0,04% com 320×320.
* Massas separadas: a distinção é pela espessura de solo no pé (`0,001·H`). Uma superfície informada à mão que passe pouco abaixo disso inclui a massa à frente do pé, e o FS dela fica alto.
* Busca em talude íngreme (`D053`): a 80°, com `kh = 0,3` e FS de 0,55, a busca ainda ficou 1,4% acima do mínimo. O FS usa até 80 divisões: com água externa sobre face de 75° a 80°, o valor ficou até 12,6% abaixo do de malha fina, a favor da segurança; sem ela, até 1,2%. Em talude com berma, o novo refino só cobre as superfícies que saem no pé da face.
* Largura da ruptura (`D056`): sem largura informada, a busca com esfera usa a largura da própria esfera, e uma ruptura mais larga pode ter FS menor (4% a 8% com 5·H). Com ela, o FS fica a até 2% do publicado com 3 a 5·H (`D060`). Com largura de 1·H, o FS fica até 10% abaixo do publicado a 75°, a favor da segurança. Não se aplica a canto nem a arco em planta.
* Trecho central (`D059`): não combina com canto, arco, sismo oblíquo nem direção calculada. Nestes dois últimos, a busca com largura máxima usa só o elipsoide, e o FS pode ficar até 7% acima do publicado em rupturas largas; há um aviso. Informado à mão com `ry` bem menor que `rx`, o FS pode sair baixo demais.
* Sismo: sem aumento de poropressão, sem perda de resistência e sem pressão hidrodinâmica da água externa.
* Camadas inclinadas: topos constantes em y e sem degraus verticais (falhas); dois pontos com o mesmo `x` são recusados.
* Sobrecarga: uma só, vertical, uniforme e na crista; não altera a poropressão.
* Carga descentrada em relação à cunha: por padrão, o método considera só o equilíbrio no sentido -x. A opção de calcular a direção de deslizamento (`D042`) considera o desvio, mas não a rotação em torno do eixo vertical.
* Sismo oblíquo (`D042`): não combina com `rx ≠ rz`, limite inferior, trinca, canto ou arco em planta, três estágios nem `kh` crítico. Os eixos do elipsoide ficam em x e y.
* Proporções do elipsoide: a busca testa só 0,5, 1, 1,5, 2 e 4. No caso de Cheng, com L/B = 4, a proporção 0,75 deu FS 1% mais baixo.
* Elipsoide com `rx ≠ rz`: não há eixo de rotação, e o FS de Bishop é aproximado (`D035`). Em seis buscas, ficou a até 1,1% do de Spencer.
* Busca da superfície crítica: o centro fica na cota da crista ou acima, e a cunha tem espessura mínima de `0,1·H`. Em solo com `φ' = 0`, o FS muda pouco com a profundidade; convém informar a cota mais baixa mínima (topo rochoso).
* Limite inferior (`D037`): sem variação em y, horizontal nos taludes em canto ou arco e, acima de 15° de inclinação, com FS de Bishop subestimado (8% a 20° e 32% a 30°, no caso da `D046`).
* Método de Spencer (`D046`): não combina com sismo oblíquo, direção calculada nem três estágios. Pode não ter solução em talude íngreme com solo coesivo; nesse caso, é preciso incluir uma trinca de tração. Não foi encontrado caso 3D publicado com base íngreme. Com camada fraca íngreme, o FS da busca variou até 0,2% entre o navegador e o Python local.
* `kh` crítico (`D049`): por Spencer, a superfície pode não ter solução com FS = 1.
* Trinca de tração (`D039`): uma só profundidade, medida da crista, e sem variação na busca; não combina com o rebaixamento em três estágios. A profundidade calculada pode não ser a mais desfavorável: no ACADS 1(b), em 3D e com trinca seca, o menor FS ocorre entre 2 e 3 m, e não a 3,8 m. Sem trinca informada, a superfície vai até o terreno, o que deixa o FS **contra a segurança** em solo coesivo. Não foi encontrado caso 3D publicado.

## Próximo passo
* Incorporar à `main` o PR das 21.4 e 21.5, após aprovação do usuário, e conferir o site `0.24.0` em produção.
* Criar a tag `etapa-21`, depois da incorporação.
* As demais opções de escopo estão em **Etapas futuras**, no `PIPELINE.md`.
