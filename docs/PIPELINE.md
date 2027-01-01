# PIPELINE.md — GeoLEM3D

## Fonte oficial (D013)
Código e documentos são mantidos no repositório GitHub `jaschiavon/geolem3d`. Os documentos de gestão ficam em `docs/`. A pasta `GEOEstab3D/` do Google Drive é apenas arquivo histórico e não deve receber novas versões.

## Autonomia do assistente de IA
* **Alterações:** sempre em uma branch, com PR. O usuário aprova a incorporação na `main`.
* **O usuário é acionado apenas para:**
  1. **Decisões** (plano e escopo de etapa, escolhas técnicas, aprovação de PR);
  2. **Ações externas** que o assistente não consegue executar (ex.: configurações da conta GitHub).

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
* **Etapa 11 (`etapa-11`) — Implementada, aguardando a incorporação à `main`:** Rebaixamento rápido não drenado, em três estágios.
  * **11.1** Face do talude por pontos, com bermas e várias inclinações, no cálculo, nas buscas, na API e no cálculo no navegador (implementada).
  * **11.2** Método em três estágios de Duncan, Wright e Wong (1990) (implementada).
  * **11.3** Site (painel e cena 3D), arquivo JSON (formato 5) e relatório (implementada).
  * **11.4** Roteiros 15 (berma) e 16 (Pilarcitos) e documentos (implementada).
