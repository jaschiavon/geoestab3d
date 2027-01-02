# PIPELINE.md — GeoLEM3D

## Fonte oficial (D013)
Código e documentos são mantidos no repositório GitHub `jaschiavon/geolem3d`. Os documentos de gestão ficam em `docs/`. A pasta `GEOEstab3D/` do Google Drive é apenas arquivo histórico e não deve receber novas versões.

## Autonomia do assistente de IA
* **Alterações:** sempre em uma branch, com PR. O usuário aprova a incorporação na `main`.
* **O usuário é acionado apenas para:**
  1. **Decisões** (plano e escopo de etapa, escolhas técnicas, aprovação de PR);
  2. **Ações externas** que o assistente não consegue executar (ex.: configurações da conta GitHub).
* **Links diretos:** sempre que pedir ao usuário para criar, abrir, aprovar ou conferir algo, o assistente inclui o link de acesso direto na mesma mensagem, já preenchido quando possível (ex.: PR, criação de tag, site em produção).

## Ciclo de cada etapa
1. Abrir uma sessão nova (para economizar tokens) e ler `PIPELINE.md`, `ESTADO.md` e `DECISOES.md` em `docs/`, na `main` atualizada.
2. Apresentar um plano sucinto e aguardar a confirmação do usuário.
3. Implementar em uma branch, com testes, e comparar com referência independente.
4. Rodar `pytest`, `npm test` e o build do frontend.
5. Atualizar os documentos em `docs/` na mesma branch e abrir o PR.
6. Incorporar à `main` apenas com aprovação do usuário.
7. Registrar a versão/tag e o próximo passo no `ESTADO.md` e encerrar a sessão.

## Etapas do projeto
* **Etapa 0 (`etapa-0`) — Concluída:** Fundação do projeto no Drive + esqueleto e smoke test no Colab.
* **Etapa 1 (`etapa-1`) — Concluída:** Núcleo mínimo funcional (Solver Bishop 3D esférico + Benchmark 2D cilíndrico).
* **Etapa 2 (`etapa-2`) — Concluída:** Correção de fragilidades e robustez numérica (elipsoide, refino de borda, tratamento de `m_alpha`, detecção de oscilação/*auto-damping*, API REST FastAPI documentada e testes de estresse).
* **Etapa 3 (`etapa-3`) — Concluída:** Recursos essenciais ao uso real e didático (poropressão / nível d'água, múltiplas camadas geotécnicas, busca da superfície crítica via Grid Search e payload didático passo a passo).
* **Etapa 4 (`etapa-4`) — Concluída:** MVP Web interativo (React + TypeScript + Vite + Three.js), validado visualmente em `http://localhost:5173/`.
* **Etapa 5 (`etapa-5`) — Concluída:** Publicação na Web (GitHub Pages, com cálculo no navegador, conforme `D012` e `D014`), validação ponta a ponta em produção, documentação final (`README.md`, `LICENSE` MIT) e exemplos acadêmicos (`EXEMPLOS_ACADEMICOS.md`).
* **Etapa 6 (`etapa-6`) — Concluída:** Uso em sala de aula.
  * **6.1** Roteiros acadêmicos completos, com testes e um caso 3D publicado.
  * **6.2** Seletor de exemplos no site.
  * **6.3** Layout para telas menores: uso completo a partir de 768 px e, abaixo disso, consulta e cálculo básico.
* **Etapa 7 (`etapa-7`) — Concluída:** Análise de taludes quaisquer.
  * **7.1** Busca da superfície crítica adaptável ao talude (implementada).
  * **7.2** Rebaixamento rápido no site, nível d'água por pontos e novo roteiro (implementada).
  * **7.3** Salvar e abrir a análise em JSON e gerar relatório para impressão (implementada).
* **Etapa 8 (`etapa-8`) — Concluída:** Sismo e sobrecarga.
  * **8.1** Sismo pseudoestático (`kh`) no núcleo.
  * **8.2** Sobrecarga uniforme em faixa da crista no núcleo.
  * **8.3** Buscas, API e cálculo no navegador; combinação com camadas e água.
  * **8.4** Site, arquivo JSON (formato 2) e relatório.
  * **8.5** Roteiros 10 e 11 e documentos.
* **Etapa 9 (`etapa-9`) — Concluída:** Camadas inclinadas.
  * **9.1** Topo das camadas por pontos no núcleo e correção da primeira camada.
  * **9.2** Buscas, API e cálculo no navegador; combinação com água, sismo e sobrecarga.
  * **9.3** Site (painel e cena 3D), arquivo JSON (formato 3) e relatório.
  * **9.4** Roteiros 12 e 13, problemas 1(c) e 1(d) da ACADS, e documentos.
* **Etapa 10 (`etapa-10`) — Concluída:** Sobrecarga retangular na crista.
  * **10.1** Comprimento finito e posição em y no núcleo (implementada).
  * **10.2** Buscas, API e cálculo no navegador; opção de testar as proporções do elipsoide (implementada).
  * **10.3** Site (painel e cena 3D), arquivo JSON (formato 4) e relatório (implementada).
  * **10.4** Roteiro 14 (Cheng et al., 2015) e documentos (implementada).
* **Etapa 11 (`etapa-11`) — Concluída:** Rebaixamento rápido não drenado, em três estágios.
  * **11.1** Face do talude por pontos, com bermas e várias inclinações, no cálculo, nas buscas, na API e no cálculo no navegador (implementada).
  * **11.2** Método em três estágios de Duncan, Wright e Wong (1990) (implementada).
  * **11.3** Site (painel e cena 3D), arquivo JSON (formato 5) e relatório (implementada).
  * **11.4** Roteiros 15 (berma) e 16 (Pilarcitos) e documentos (implementada).
* **Etapa 12 (`etapa-12`) — Concluída:** Talude em canto ou em arco em planta.
  * **12.1** Forma em planta no núcleo: canto (ângulo) e arco (raio), convexos e côncavos, com água externa, rebaixamento, sismo e sobrecarga retangular (implementada).
  * **12.2** Buscas, API e cálculo no navegador, com comparação com o talude reto de mesma seção (implementada).
  * **12.3** Site (painel e cena 3D), arquivo JSON (formato 6) e relatório (implementada).
  * **12.4** Roteiro 17 (cone de Huang et al., 2002) e documentos (implementada).
* **Etapa 13 (`etapa-13`) — Concluída:** Sismo vertical, `kh` crítico e correção dos taludes íngremes.
  * **13.1** Massas separadas à frente do pé fora do cálculo, nas análises e nas buscas (implementada).
  * **13.2** Sismo vertical (`kv`) no núcleo, nas buscas, na API e no cálculo no navegador (implementada).
  * **13.3** `kh` crítico (FS = 1), de uma superfície e na busca (implementada).
  * **13.4** Site (painel e resultados), arquivo JSON (formato 7) e relatório (implementada).
  * **13.5** Roteiro 18 (Loukidis et al., 2003) e documentos (implementada).
* **Etapa 14 (`etapa-14`) — Concluída:** Camada fraca ou topo rochoso cortando a superfície.
  * **14.1** Correção do braço de momento no FS 3D (implementada).
  * **14.2** Corte da superfície por um limite inferior, horizontal ou por pontos, no núcleo (implementada).
  * **14.3** Buscas, API e cálculo no navegador (implementada).
  * **14.4** Site (painel e cena 3D), arquivo JSON (formato 8) e relatório (implementada).
  * **14.5** Roteiro 19 (Fredlund e Krahn, 1977; Lam e Fredlund, 1993) e documentos (implementada).
* **Etapa 15 (`etapa-15`) — Concluída:** Trinca de tração na crista.
  * **15.1** Trinca vertical, seca ou com água, no núcleo (implementada).
  * **15.2** Buscas, API e cálculo no navegador (implementada).
  * **15.3** Site (painel e cena 3D), arquivo JSON (formato 9) e relatório (implementada).
  * **15.4** Roteiro 20 (ACADS 1(b)) e documentos (implementada).
* **Etapa 16 (`etapa-16`) — Concluída:** Direção de deslizamento e sismo em qualquer direção.
  * **16.1** Bishop com equilíbrio de momentos em duas direções, no núcleo (implementada).
  * **16.2** Buscas, API e cálculo no navegador (implementada).
  * **16.3** Site (painel e cena 3D), arquivo JSON (formato 10) e relatório (implementada).
  * **16.4** Roteiro 21 (Wan et al., 2018) e documentos (implementada).
* **Etapa 17 (`etapa-17`) — Concluída:** Método de Spencer em 3D.
  * **17.1** Equilíbrio global de forças e de momentos, no núcleo, com Bishop como padrão (implementada).
  * **17.2** Buscas, API e cálculo no navegador (implementada).
  * **17.3** Site (painel, resultados e aba Didático), arquivo JSON (formato 11) e relatório (implementada).
  * **17.4** Roteiro 22 (camada fraca sobre rocha inclinada) e documentos (implementada).
* **Etapa 18 (`etapa-18`) — Concluída:** `kh` crítico pelo método de Spencer.
  * **18.1** Solução direta com FS = 1, com `kv = λ·kh`, no núcleo (implementada).
  * **18.2** Busca, API e cálculo no navegador (implementada).
  * **18.3** Site (painel e resultados), arquivo JSON (formato 12) e relatório (implementada).
  * **18.4** Comparação com Loukidis et al. (2003) no Roteiro 18, Roteiro 23 (camada fraca sobre rocha a 15°) e documentos (implementada).
  * **18.5** Correção da cena 3D: terreno que contém toda a cunha e todas as colunas desenhadas (implementada).
* **Etapa 19 (`etapa-19`) — Concluída:** busca do `kh` crítico e do FS com sismo em talude íngreme.
  * **19.1** Refino entre as superfícies que vão do pé à crista (implementada).
  * **19.2** Malha mais fina na busca do `kh` crítico (implementada).
  * **19.3** Comparação com Michalowski e Martel (2011) e com uma otimização à parte em 100 casos (implementada).
  * **19.4** Site, Roteiro 24 (talude de 60°) e documentos (implementada).
* **Etapa 20 (`etapa-20`) — Concluída:** largura máxima da ruptura.
  * **20.1** Largura máxima na busca, para o FS e o `kh` crítico, por Bishop e Spencer (implementada).
  * **20.2** Comparação com Michalowski e Martel (2011) e com uma otimização à parte (implementada).
  * **20.3** API e cálculo no navegador (implementada).
  * **20.4** Site (painel, resultados e cena 3D), arquivo JSON (formato 13) e relatório (implementada).
  * **20.5** Roteiro 25 (escavação de 30 m) e documentos (implementada).
* **Etapa 21 (`etapa-21`) — Em andamento:** trecho central plano na ruptura larga.
  * **21.1** Superfície com trecho central de seção constante entre as duas metades do elipsoide, no núcleo (implementada).
  * **21.2** Uso na busca com largura máxima, para o FS e o `kh` crítico, por Bishop e Spencer (implementada).
  * **21.3** API e cálculo no navegador (implementada).
  * **21.4** Site (painel, resultados, aba Didático e cena 3D), arquivo JSON (formato 14) e relatório (implementada).
  * **21.5** Exemplo 25, Roteiro 26 (ruptura larga) e documentos (implementada).

## Etapas futuras
Opções levantadas nas Etapas 12 a 21, a fazer por decisão do usuário. A ordem não está definida.

| Opção | Limitação que resolve | Ganho | Dificuldade | Referência para validação |
|---|---|---|---|---|
| Proporção `ry/rx` contínua na busca | Só cinco proporções testadas | Baixo: em sete casos testados na Etapa 14, 1% em um, 0,3% em outro e nulo nos demais | Baixa; a busca pode ficar mais lenta | Cheng et al. (2015), já usado na Etapa 10. Serve para o FS; não informa centro nem raios |
| Profundidade mais desfavorável da trinca | Profundidade fixa na busca (`D039`) | Baixo: com trinca seca, em 3D, até 0,7% no FS e de 0,021 para 0,018 no `kh` crítico a 75°. Em outros três taludes (Etapa 20), até 0,4% com trinca seca e nulo com ela cheia | Média; mais uma variável na busca | Zhang et al. (2021, *J. Mountain Science*, 18(12), 3336–3347), tabela 2, 2D, com a trinca mais desfavorável a 45°, 60° e 75°: serve. Um cálculo à parte, com trinca seca, coincidiu em 8 dos 9 valores, até 0,002. No outro (75°, `kh = 0,2`), deu 0,52, contra 0,679; a causa não foi investigada |
| Ruptura em um dos lados de um canto em planta | Só superfícies no eixo de simetria (`D030`) | Quase nulo em solo homogêneo: em cinco solos, com cantos convexos de 90° e 135° e esfera, o FS fora do eixo ficou de 0% a 0,6% abaixo do FS do talude reto, que a busca já informa. Cantos côncavos e cargas junto ao canto não foram testados | Média, com a direção da Etapa 16 | Nian et al. (2012), no manual do Slide3 (#8 e #9): não serve. Na figura do #8, a superfície crítica é cortada pelo limite lateral do modelo, recurso que o programa não tem |
| Elipsoide girado em planta | Eixos do elipsoide sempre em x e y | Até 3% no Exemplo 4 de Wan et al., com sismo transversal | Média; mais uma variável na busca | Wan et al. (2018), exemplo 4, só para F/F0 e direção |
| Sismo oblíquo com limite inferior, trinca, canto ou arco, `rx ≠ rz` e `kh` crítico | Combinações recusadas (`D042`) | Depende do caso | Média | Não pesquisada |
| Várias sobrecargas, também em bermas e no pé, com variação em x | Uma só carga, uniforme e na crista | Alto: uma carga só na berma não pode ser informada. Com 60 kPa em toda a berma do Exemplo 15, o FS da busca cai de 1,90 para 1,36 com carga ilimitada em y, 1,54 com 6 m de comprimento e 1,77 com 3 m (Etapa 21). Se já houver 60 kPa na crista, a carga na berma quase não muda o mínimo | Média; muda painel, cena e arquivo | LEAME (Huang, 2014), exemplo 3D 1, com duas cargas de 480 kPa na crista: serve em 2D (cálculo à parte de 0,943, contra 0,949). Em 3D não foi reproduzido: 1,54 a 1,69 com a carga só nos 3 m e 0,98 com ela em toda a cunha, contra 1,121; o texto não dá a superfície nem diz como a carga entra nas pontas. A figura traz 450 kPa, e o texto, 480. ACADS 4, no manual do Slide2 (#9), e o #60 não servem: o primeiro não tem superfície circular, e o segundo tem grampos |
| Descida após a crista (barragens e aterros com seção completa) | Face por pontos sem descidas | Baixo: 0,6% em Talbingo, nulo em aterro homogêneo e até 2% em aterro de 10 m sobre argila mole, com crista de 3 m. O FS atual é menor, a favor da segurança | Média | ACADS 2(b), barragem de Talbingo: serve, com círculo e geometria completos. Um cálculo à parte com a descida deu 2,209 (Bishop) e 2,293 (Spencer), contra 2,208 e 2,292 |
| Spencer em três estágios | Combinação recusada (`D046`) | Baixo: até 0,2% em USACE e Pilarcitos | Média a alta: com camada fraca sobre rocha a 15°, um cálculo à parte convergiu para forças entre colunas a −30°, sem sentido físico, e o FS caiu de 1,39 para 1,15 | USACE (apêndice G) e Pilarcitos: só validam casos em que os dois métodos quase coincidem |
| Spencer com sismo oblíquo | Combinação recusada (`D046`) | Até 1,8% em `F/F0` no Exemplo 4 de Wan et al. (`D043`) | Média | Wan et al. (2018), exemplo 4, só para `F/F0` e direção |
| Malha mais fina na busca do FS em talude íngreme | Limite de 80 divisões (`D053`) | Em 96 casos de 45° a 80°, o maior erro cairia de 1,2% para 0,3% sem água externa, e de 12,6% para 4,4% com ela; quase sempre a favor da segurança. Em oito casos com água (Etapa 21), a busca ficou até 4% abaixo da malha fina a 75° com o nível a meia altura, 7% com ele a 0,9·H e 9% a 80° | Baixa; a busca fica em média 15% a 20% mais lenta até 60° e cerca de 50% a partir de 75° (máximo de 2 vezes), e o FS de quase todas as buscas muda | Integração com malha fina e equivalência do talude submerso; não foi encontrado caso publicado. Com água externa sobre face íngreme, dividir as colunas na linha da face pode ser mais eficaz; a divisão nas linhas de corte, usada no trecho central (`D059`), é um ponto de partida |
| Largura máxima em talude em canto ou arco | Combinação recusada (`D056`) | Não estimado | Média: a largura deixa de ser proporcional a `ry` | Não pesquisada |
| Trecho central com sismo oblíquo | Combinação recusada (`D059`) | Não estimado; com sismo frontal, a forma reduz o FS em 2% a 6% com largura de 3 a 5·H | Média: falta validar o equilíbrio transversal com o trecho central | Não pesquisada |
