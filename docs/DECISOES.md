# DECISOES.md — GEOEstab3D

Registro apenas por acréscimo (uma decisão nova substitui a antiga).

---

### D001 — Arquitetura Web (Backend Python + Frontend React/Three.js)
* **Data:** 2026-12-30
* **Motivo:** Facilita o acesso em sala de aula sem instalação local pesada (multiplataforma) e mantém o núcleo numérico em Python (NumPy/SciPy), acessível para extensão por alunos e pesquisadores.
* **Alternativas descartadas:** Desktop científico (PyQt/PyVista) e core em C++/Rust (complexidade prematura para o MVP).

### D002 — Método inicial: Bishop 3D Simplificado + Mohr-Coulomb + Esfera/Elipsoide
* **Data:** 2026-12-30
* **Motivo:** Método consolidado na literatura, numericamente adequado para um MVP didático e de fácil comparação com casos clássicos e com Bishop 2D no limite cilíndrico.
* **Alternativas descartadas:** Iniciar com métodos gerais de equilíbrio completo (Morgenstern-Price/Spencer) ou otimização meta-heurística antes de validar o núcleo geométrico.

### D003 — Foco inicial didático
* **Data:** 2026-12-30
* **Motivo:** Priorizar visualização de colunas, vetores de força e equações passo a passo para ensino e pesquisa introdutória antes de importar malhas topográficas complexas.

### D004 — Licença MIT
* **Data:** 2026-12-30
* **Motivo:** Máxima liberdade para uso, adaptação, publicação acadêmica e reutilização em projetos educacionais sem barreiras jurídicas.
* **Alternativas descartadas:** GPLv3 (copyleft forte poderia dificultar integrações acadêmicas futuras).

### D005 — Nome do projeto: GEOEstab3D
* **Data:** 2026-12-30
* **Motivo:** Nome claro e direto em português para identificação do software.

### D006 — Fluxo de desenvolvimento com ecossistema Google (Etapas 0–3)
* **Data:** 2026-12-30
* **Motivo:** Utilizar os recursos já disponíveis na conta Google do usuário: Notebook (GeoLEM3D) como memória viva dos documentos `.md`, Google Drive como armazenamento do projeto/snapshots e Google Colab para execução dos scripts Python (NumPy/SciPy) e testes (`pytest`). Migração para GitHub fica opcional a partir das Etapas 4 e 5 (frontend React/Three.js e publicação open-source).
* **Alternativas descartadas:** Exigir repositório GitHub e ambiente local desde a Etapa 0 (fricção desnecessária para a fase do núcleo numérico).

### D007 — Backup contínuo dos documentos da pipeline no Google Drive *(substituída por D008)*
* **Data:** 2026-12-30
* **Motivo:** Salvar sempre as versões atualizadas de `ESTADO.md`, `README.md`, `PIPELINE.md` e `DECISOES.md` em `GEOEstab3D/docs/` no Google Drive como backup versionado, além das instruções para atualização manual no Notebook GeoLEM3D.

### D008 — `GEOEstab3D/docs/` no Google Drive como fonte única de verdade da pipeline
* **Data:** 2026-12-30
* **Substitui:** D007 (e atualiza a parte de gestão documental da D006).
* **Motivo:** Eliminar o trabalho manual de copiar e atualizar os arquivos `.md` no Notebook GeoLEM3D a cada etapa. Os arquivos `PIPELINE.md`, `ESTADO.md`, `DECISOES.md` e `README.md` passam a ser lidos e gravados diretamente em `GEOEstab3D/docs/` no Google Drive (sempre considerando a versão mais recente por `modifiedTime`). O Notebook fica opcional apenas para histórico ou referências fixas.

### D009 — Autonomia de gravação no Google Drive e mínima dependência do usuário
* **Data:** 2026-12-30
* **Complementa:** D008.
* **Motivo:** Acelerar o desenvolvimento eliminando interrupções para tarefas operacionais manuais. O Gemini deve gravar/enviar autonomamente todos os arquivos criados ou atualizados do projeto diretamente nas pastas correspondentes em `GEOEstab3D/` no Google Drive, sem pedir que o usuário salve manualmente. A interação com o usuário deve se restringir ao mínimo necessário: **decisões** (aprovações, escolhas técnicas/de escopo) e ações que o Gemini não consegue executar diretamente (como rodar notebooks no Google Colab).

### D010 — Estratégia de distribuição final: Publicação na Web
* **Data:** 2026-12-30
* **Motivo:** Eliminar a necessidade de o usuário final baixar, instalar ou configurar Python, Node.js ou pacotes locais. A versão final será publicada diretamente na web — frontend estático (build de produção Vite/React/Three.js, ex.: Vercel, Netlify ou GitHub Pages) conectado à API REST FastAPI hospedada em nuvem (ex.: Render ou Railway).
* **Alternativas descartadas:** Instalador local Windows (`.exe` com PyInstaller/Inno Setup) e scripts de instalação automática de dependências (`.bat`/PowerShell), que ainda exigiriam download, execução local e permissões de administrador.
