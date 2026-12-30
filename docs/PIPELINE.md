# PIPELINE.md — GEOEstab3D

## Fonte oficial da documentação
A partir da decisão **D008**, os documentos de gestão (`PIPELINE.md`, `ESTADO.md`, `DECISOES.md`, `README.md`, `DEPLOY_WEB.md` e `EXEMPLOS_ACADEMICOS.md`) são mantidos diretamente em **`GEOEstab3D/docs/`** no Google Drive (considerando sempre a versão mais recente por `modifiedTime`).

## Política de autonomia do Gemini (D009)
* **Gravação autônoma no Google Drive:** Sempre que o Gemini criar ou atualizar qualquer arquivo do projeto (código em `backend/` ou `frontend/`, testes em `tests/`, notebooks `.ipynb`, arquivos de configuração ou documentos `.md` em `docs/`), ele **deve gravá-lo/enviá-lo diretamente** para a pasta correspondente em `GEOEstab3D/` no Google Drive, sem pedir confirmação prévia para salvar e sem solicitar que o usuário baixe, copie ou suba o arquivo manualmente.
* **Mínima dependência do usuário:** O Gemini deve executar de forma autônoma tudo o que estiver ao seu alcance técnico (busca, leitura, criação de arquivos, organização e upload no Drive). O usuário só deve ser acionado para:
  1. **Decisões** (aprovação de plano/escopo de etapa, escolhas técnicas/arquiteturais, resolução de trade-offs ou incorporação final após validação);
  2. **Ações externas inacessíveis ao Gemini** (ex.: executar células no Google Colab, conectar contas GitHub/Render/Vercel para deploy ou autorizações de conta).
* **Controle de versão/duplicação no Drive:** Ao enviar um arquivo com o mesmo nome, o Gemini deve informar brevemente o que foi gravado e sempre considerar a versão mais recente (`modifiedTime`) ao ler arquivos do projeto. Se um upload falhar por erro técnico, deve relatar o motivo exato e só então oferecer fallback manual.

## Ciclo de cada etapa
1. Abrir sessão nova lendo `PIPELINE.md`, `ESTADO.md` e `DECISOES.md` diretamente em `GEOEstab3D/docs/` no Google Drive (versões mais recentes por `modifiedTime`) e conferir os arquivos existentes.
2. Apresentar um plano sucinto e aguardar **decisão/confirmação** do usuário.
3. Trabalhar na estrutura/snapshot da etapa (`etapa-N`), gravando autonomamente os arquivos criados diretamente nas pastas correspondentes em `GEOEstab3D/` no Google Drive.
4. Implementar com testes e comparar com referência independente.
5. Solicitar ao usuário apenas a execução/validação externa quando aplicável; recebidos os resultados, atualizar e gravar autonomamente os documentos `.md` diretamente em `GEOEstab3D/docs/`.
6. Incorporar os arquivos validados na pasta principal apenas com aprovação do usuário.
7. Registrar a versão/tag no `ESTADO.md` (gravado autonomamente em `GEOEstab3D/docs/`) e encerrar a sessão.

## Etapas do projeto
* **Etapa 0 (`etapa-0`) — Concluída:** Fundação do projeto no Drive + esqueleto e smoke test no Colab.
* **Etapa 1 (`etapa-1`) — Concluída:** Núcleo mínimo funcional (Solver Bishop 3D esférico + Benchmark 2D cilíndrico).
* **Etapa 2 (`etapa-2`) — Concluída:** Correção de fragilidades e robustez numérica (elipsoide, refino de borda, tratamento de `m_alpha`, detecção de oscilação/*auto-damping*, API REST FastAPI documentada e testes de estresse).
* **Etapa 3 (`etapa-3`) — Concluída:** Recursos essenciais ao uso real e didático (poropressão / nível d'água, múltiplas camadas geotécnicas, busca da superfície crítica via Grid Search e payload didático passo a passo).
* **Etapa 4 (`etapa-4`) — Concluída:** MVP Web interativo (React + TypeScript + Vite + Three.js), validado visualmente em `http://localhost:5173/`.
* **Etapa 5 (`etapa-5`) — Em andamento:** Publicação na Web (Render + Vercel, conforme `D010`), validação ponta a ponta em produção, documentação final (`README.md`, `LICENSE` MIT) e exemplos acadêmicos (`EXEMPLOS_ACADEMICOS.md`).
