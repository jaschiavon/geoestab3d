# DECISOES.md — GeoLEM3D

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

### D005 — Nome do projeto: GEOEstab3D *(substituída por D011)*
* **Data:** 2026-12-30
* **Motivo:** Nome claro e direto em português para identificação do software.

### D006 — Fluxo de desenvolvimento com ecossistema Google (Etapas 0–3)
* **Data:** 2026-12-30
* **Motivo:** Utilizar os recursos já disponíveis na conta Google do usuário: Notebook (GeoLEM3D) como memória viva dos documentos `.md`, Google Drive como armazenamento do projeto/snapshots e Google Colab para execução dos scripts Python (NumPy/SciPy) e testes (`pytest`). Migração para GitHub fica opcional a partir das Etapas 4 e 5 (frontend React/Three.js e publicação open-source).
* **Alternativas descartadas:** Exigir repositório GitHub e ambiente local desde a Etapa 0 (fricção desnecessária para a fase do núcleo numérico).

### D007 — Backup contínuo dos documentos da pipeline no Google Drive *(substituída por D008)*
* **Data:** 2026-12-30
* **Motivo:** Salvar sempre as versões atualizadas de `ESTADO.md`, `README.md`, `PIPELINE.md` e `DECISOES.md` em `GEOEstab3D/docs/` no Google Drive como backup versionado, além das instruções para atualização manual no Notebook GeoLEM3D.

### D008 — `GEOEstab3D/docs/` no Google Drive como fonte única de verdade da pipeline *(substituída por D013)*
* **Data:** 2026-12-30
* **Substitui:** D007 (e atualiza a parte de gestão documental da D006).
* **Motivo:** Eliminar o trabalho manual de copiar e atualizar os arquivos `.md` no Notebook GeoLEM3D a cada etapa. Os arquivos `PIPELINE.md`, `ESTADO.md`, `DECISOES.md` e `README.md` passam a ser lidos e gravados diretamente em `GEOEstab3D/docs/` no Google Drive (sempre considerando a versão mais recente por `modifiedTime`). O Notebook fica opcional apenas para histórico ou referências fixas.

### D009 — Autonomia de gravação no Google Drive e mínima dependência do usuário *(substituída por D013)*
* **Data:** 2026-12-30
* **Complementa:** D008.
* **Motivo:** Acelerar o desenvolvimento eliminando interrupções para tarefas operacionais manuais. O Gemini deve gravar/enviar autonomamente todos os arquivos criados ou atualizados do projeto diretamente nas pastas correspondentes em `GEOEstab3D/` no Google Drive, sem pedir que o usuário salve manualmente. A interação com o usuário deve se restringir ao mínimo necessário: **decisões** (aprovações, escolhas técnicas/de escopo) e ações que o Gemini não consegue executar diretamente (como rodar notebooks no Google Colab).

### D010 — Estratégia de distribuição final: Publicação na Web
* **Data:** 2026-12-30
* **Motivo:** Eliminar a necessidade de o usuário final baixar, instalar ou configurar Python, Node.js ou pacotes locais. A versão final será publicada diretamente na web — frontend estático (build de produção Vite/React/Three.js, ex.: Vercel, Netlify ou GitHub Pages) conectado à API REST FastAPI hospedada em nuvem (ex.: Render ou Railway).
* **Alternativas descartadas:** Instalador local Windows (`.exe` com PyInstaller/Inno Setup) e scripts de instalação automática de dependências (`.bat`/PowerShell), que ainda exigiriam download, execução local e permissões de administrador.

### D011 — Novo nome do projeto: GeoLEM3D
* **Data:** 2026-12-30
* **Substitui:** D005.
* **Motivo:** Decisão do autor do projeto. O nome passa a valer na interface, na API, no serviço do Render (`geolem3d-api`), no repositório GitHub (`geolem3d`) e no endereço do site (`/geolem3d/`).
* **Exceção:** a pasta `GEOEstab3D/` e os arquivos `GEOEstab3D_*` do Google Drive mantêm o nome antigo, assim como os registros D001 a D010.

### D012 — Frontend no GitHub Pages
* **Data:** 2026-12-30
* **Complementa:** D010 (substitui a Vercel como hospedagem do frontend).
* **Motivo:** O frontend já está publicado no GitHub Pages pela branch `gh-pages`, porque a fila gratuita do GitHub Actions ficou travada. O backend segue previsto para o Render.

### D013 — Repositório GitHub como fonte oficial do projeto
* **Data:** 2026-12-30
* **Substitui:** D008 e D009.
* **Motivo:** O Google Drive acumulou várias versões do mesmo arquivo, sem histórico claro. Código e documentos passam a ser mantidos no repositório `jaschiavon/geolem3d`, com alterações em branch e PR aprovado pelo usuário. A pasta `GEOEstab3D/` do Drive fica apenas como arquivo histórico, incluindo os notebooks de teste das Etapas 0 a 3.

### D014 — Cálculo no navegador (Pyodide), sem servidor
* **Data:** 2026-12-30
* **Substitui:** a parte de backend em nuvem da D010 (Render/Railway). Atualiza a D012.
* **Motivo:** O GitHub Pages não executa Python no servidor. Com o Pyodide, o núcleo em `backend/` roda no computador de quem acessa: tudo fica no GitHub, sem outra conta, sem servidor suspenso por inatividade e sem disputa de recursos em sala de aula.
* **Como:** `backend/browser.py` faz a ponte em JSON, com o mesmo formato da API; um Web Worker carrega o Python; Pyodide e NumPy são servidos pelo próprio site. A simulação simplificada em TypeScript (`converged_mock`) foi removida.
* **Consequência:** O primeiro acesso baixa cerca de 19 MB (menos com compressão). A API FastAPI continua no repositório para uso local ou em servidor próprio.
* **Alternativas descartadas:** Render (conta adicional e até cerca de 1 min para reativar) e reescrever o solver em TypeScript (duas implementações para manter).

### D015 — Fonte única dos exemplos acadêmicos
* **Data:** 2026-12-30
* **Motivo:** As entradas dos roteiros estavam incompletas no documento e diferiam do que o site fazia (ex.: faixa da busca automática). Agora ficam em `frontend/src/examples/roteiros.json`, usado pelo seletor do site, e `tests/test_roteiros.py` confere esse arquivo com o núcleo e com `EXEMPLOS_ACADEMICOS.md`.
* **Caso 3D publicado:** elipsoide de Zhang (1988), sobre o talude de Fredlund e Krahn (1977).
* **Alternativas descartadas:** esfera em argila de Hungr et al. (1989), porque a geometria completa não foi encontrada em fonte aberta e o valor de referência (1.402) foi contestado por Silvestri (2006).

### D016 — Água acima do terreno
* **Data:** 2026-12-30
* **Motivo:** Com o nível d'água acima do terreno, o núcleo aplicava a poropressão, mas ignorava a água externa. A carga efetiva ficava negativa perto do pé e o FS era subestimado (Exemplo 3: `0.953839`; corrigido: `1.728234`).
* **Como:** cada coluna submersa recebe o peso da água (`Pw`) e a parcela do empuxo horizontal sobre a face (`Hw`): `N = W + Pw − u·A` e `D = (W + Pw)·sen α_x − Hw`. Casos sem água acima do terreno não mudam.
* **Validação:** talude submerso equivalente ao seco com `γ' = γ − γw`; em submersão parcial, momento equivalente ao empuxo de Arquimedes.
* **Limitação:** em elipsoides com `rx ≠ rz`, o braço do empuxo é aproximado, como o próprio momento motor do método.

### D017 — Busca da superfície crítica adaptável ao talude
* **Data:** 2026-12-31
* **Motivo:** A faixa fixa de 27 esferas só servia para o talude de 10 m, e nele o mínimo ficava no limite da faixa (`x0 = 0`).
* **Como:** a superfície é definida por `x0`, `z0` e pela cota do ponto mais baixo. A varredura usa uma faixa proporcional ao talude; o refino local parte das melhores regiões e pode sair da faixa. Os limites são opcionais, e o site avisa quando o mínimo cai em um deles.
* **Malha:** ajustada a cada superfície, para manter a mesma quantidade de colunas na largura da cunha. **Aplicar** usa a malha da busca, então o FS da análise é igual ao da tabela.
* **Restrições:** centro na cota da crista ou acima (evita parede vertical no topo da cunha) e espessura mínima de `0,1·H` (evita rupturas "de casca" em solo sem coesão).
* **API:** novo `POST /search/auto`. O `POST /search`, com grade informada pelo usuário, continua igual.
* **Validação:** problema 1(a) da ACADS (Giam e Donald, 1989), em 2D e 3D, e taludes semelhantes com o mesmo `c/(γH)`.

### D018 — Rebaixamento rápido em tensões efetivas
* **Data:** 2026-12-31
* **Motivo:** O núcleo já aceitava um perfil de nível d'água, mas o usuário teria de montar o perfil à mão para simular o rebaixamento.
* **Como:** novo modo `drawdown` na API e no navegador, com nível inicial (`z_water`) e final (`z_drawdown`). `drawdown_pore_pressure` (`backend/geometry.py`) gera o perfil `z_w = min(inicial, max(terreno, final))`. O site calcula também o FS antes do rebaixamento, com a mesma superfície e malha.
* **Hipóteses:** sem dissipação de poropressão, nível inicial horizontal e parâmetros `c'` e `φ'`.
* **Perfil por pontos:** opção separada no site. Pontos com o mesmo `x` passam a ser recusados, porque a cota seria ambígua.
* **Validação:** sem rebaixamento, igual ao nível horizontal; rebaixamento total, igual a `ru = γw/γ`; ábacos de Morgenstern (1963), em 2D, com diferença de até 2%.
* **Alternativa descartada:** análise não drenada em estágios (Duncan, Wright e Wong, 1990), que exige parâmetros de resistência não drenada e outro procedimento de cálculo.

### D019 — Arquivo JSON da análise e relatório pelo navegador
* **Data:** 2026-12-31
* **Motivo:** Permitir retomar, entregar e compartilhar uma análise sem servidor nem conta.
* **Arquivo:** guarda as entradas em uso, os limites da busca, a identificação e o FS. Os resultados são recalculados ao abrir, e o site avisa se o FS diferir do salvo em mais de `0.0001`. O campo `versao_formato` (atual: `1`) permite mudar o formato sem perder arquivos antigos.
* **Validação:** a estrutura é conferida em `frontend/src/analysis/file.ts`, antes de alterar a tela; os limites físicos continuam só no núcleo Python. A malha do arquivo é limitada a 500 × 500, para não travar o cálculo.
* **Relatório:** página de impressão do navegador ("Salvar como PDF"), com um resumo, sem a tabela de colunas. Só é gerado quando o resultado corresponde às entradas na tela; a busca entra apenas se tiver sido feita com esses mesmos dados.
* **Testes:** `npm test` usa o executor do próprio Node, sem nova dependência, e requer Node 22.18 ou mais recente. O build continua funcionando no Node 20.
* **Alternativas descartadas:** guardar os resultados completos (arquivo grande e sujeito a ficar incoerente com as entradas) e biblioteca para gerar PDF (mais uma dependência, com aumento do site).

### D020 — Sismo pseudoestático e sobrecarga na crista
* **Data:** 2026-12-31
* **Motivo:** Verificação de taludes com carregamento sísmico e com carga na crista (aterro, edificação, tráfego).
* **Sismo:** força `kh·W` em cada coluna, no sentido do deslizamento, aplicada no centro de gravidade (ponderado pelo peso das camadas). Entra só na parcela solicitante, porque o método de Bishop obtém a força normal pelo equilíbrio vertical. Usa o peso total do solo, incluindo a água dos poros.
* **Sobrecarga:** `Q = q · área coberta da coluna`, em uma faixa da crista com comprimento ilimitado em y. Entra na força normal e na parcela solicitante. Uma coluna cortada pelo limite da faixa recebe só a parte coberta.
* **Equação:** `D = (W + Pw + Q)·sen α_x − Hw + kh·[W·(z0 − z_g) + Q·(z0 − z_topo)]/r`, com `r` igual à distância do eixo à base da coluna.
* **Escolhas do usuário:** sem `kv`; o sismo age também na sobrecarga; faixa só na crista.
* **Hipóteses:** nem o sismo nem a sobrecarga alteram a poropressão, inclusive com `ru`; sem pressão hidrodinâmica no reservatório e sem redução da resistência do solo. Em elipsoides com `rx ≠ rz`, o braço é aproximado, como em `D016`.
* **API:** campos opcionais `kh` e `surcharge` (`q`, `x_start`, `x_end`) em `/analyze`, `/search` e `/search/auto`. Sem eles, os resultados são idênticos aos da versão anterior.
* **Validação:** Loukidis et al. (2003), pelo manual do Slide (problema 62), com diferença de até 0,003 no FS; programa aberto `xslope` 1.2.2, em 2D, com diferença de até 0,05% em 11 combinações de sismo, sobrecarga, camadas e água; capacidade de carga com `φ = 0` (`Nc = 5,52`); em 3D, integração numérica independente, com diferença menor que 0,3%.
* **Lacuna:** não foi encontrado um caso 3D publicado com sismo e camadas horizontais. O exemplo 1(d) da ACADS tem camadas inclinadas, que o programa não aceita.

### D021 — Sismo e sobrecarga no site, no arquivo e no relatório
* **Data:** 2026-12-31
* **Site:** seção **Sismo e sobrecarga**, desligada por padrão. Com sismo, o site calcula também o FS sem sismo, com a mesma superfície e malha, e mostra os dois valores. No rebaixamento, sismo e sobrecarga valem antes e depois.
* **Arquivo:** formato `2`, com os campos opcionais `kh`, `surcharge` e `fs_sem_sismo`. Os arquivos do formato `1` (até a versão 0.9.0) continuam abrindo. A versão 0.9.0 recusa arquivos do formato `2`, em vez de ignorar as cargas e mostrar outro FS.
* **Testes:** `tests/fixtures/analises-0.9.0.json` guarda 8 análises geradas pelo código da versão 0.9.0, conferidas no site e no núcleo.

### D022 — Camadas com topo por pontos
* **Data:** 2026-12-31
* **Motivo:** Analisar taludes com camadas inclinadas, em cunha ou que afloram na face.
* **Como:** campo opcional `top_profile` na camada, com pontos `(x, z)`, trechos retos e sem variação em y. Além dos extremos, a cota é constante, como no nível d'água (`D018`). `z_top` continua valendo para topos horizontais.
* **Ordem:** só com topos horizontais, a das cotas, como antes. Com algum topo por pontos, vale a ordem da lista, de cima para baixo.
* **Camadas que se cruzam (escolha do usuário):** a de cima prevalece e corta a de baixo, com aviso se isso ocorrer dentro da cunha. Topos coincidentes dão espessura zero: é assim que uma camada termina dentro do talude.
* **Colunas:** as cotas são lidas no centro da coluna. Peso e centro de gravidade somam os trechos de cada camada; a resistência é a da camada na base. Água, sismo e sobrecarga não mudam de formulação.
* **Validação:** problemas 1(c) e 1(d) da ACADS (Giam e Donald, 1989), em 2D (Slide) e em 3D (Slide3, Scoops3D e CLARA-W), com diferença de até 0,3% em 2D e 0,9% em 3D; `xslope` 1.2.2, em 2D, e integração numérica independente, em 3D, com diferença de até 0,04%.
* **Superfície do Scoops3D:** o manual (USGS, TM 14-A1) não informa centro nem raio. A faixa da busca (centro entre as cotas 40 e 55 m, volume de 500 a 5000 m³) foi obtida dos arquivos de entrada dos exemplos, em uma cópia não oficial (GitHub, `Doug1500/scoops3d`). Um cálculo à parte, com essa faixa, deu `1.520` e `1.093`.
* **Lacuna da D020:** o caso 1(d) passa a ser a comparação 3D publicada com sismo, mas com camadas inclinadas. Com camadas horizontais, continua sem caso publicado.
* **Alternativa descartada:** recusar camadas que se cruzam, o que obrigaria o usuário a calcular os pontos de interseção.

### D023 — A primeira camada vai até o terreno
* **Data:** 2026-12-31
* **Erro corrigido:** com o topo da primeira camada abaixo do terreno, o trecho acima dele recebia o peso do solo homogêneo, que o painel esconde quando há camadas. Se a base da coluna ficasse nesse trecho, a resistência era a da camada **mais profunda**.
* **Como:** a primeira camada passa a ir até o terreno, em peso e resistência, com aviso. Vale também para camadas horizontais (escolha do usuário).
* **Consequência:** o FS muda só nas análises em que isso ocorria. Exemplo de teste: de `0.4193` para `0.4521`. Ao abrir um arquivo antigo afetado, o site avisa que o FS recalculado difere do salvo (`D019`).
* **Alternativa descartada:** corrigir só com camadas inclinadas, mantendo o erro nas horizontais.

### D024 — Camadas inclinadas no site, no arquivo e no relatório
* **Data:** 2026-12-31
* **Painel:** cada camada tem topo **horizontal** ou **por pontos**. Com algum topo por pontos, aparecem botões para mudar a ordem, porque ela define qual camada prevalece (`D022`). Ao passar o primeiro topo para pontos, a lista é posta na ordem das cotas, que era a que valia até ali.
* **Cena 3D:** as camadas aparecem como faixas coloridas nas laterais do talude, com o topo no interior, já cortadas pelo terreno e pela camada de cima. A câmera passa a acompanhar a posição e o comprimento do talude; antes, um talude longe da origem ficava fora da vista. Mudar a geometria do talude volta a vista ao enquadramento inicial.
* **Arquivo:** formato `3`, em que a camada pode ter `top_profile` no lugar de `z_top`. Os formatos `1` e `2` continuam abrindo. A versão 0.10.0 recusa o formato `3`.
* **Relatório:** camadas na ordem do cálculo, com os pontos do topo. Foi retirada a linha que dizia que o solo acima da primeira camada usava o peso do solo homogêneo, incorreta desde a `D023`.
* **Testes:** `tests/fixtures/analises-0.10.0.json` guarda 13 análises geradas pelo código da tag `etapa-8`. Uma delas é afetada pela `D023` e confere o aviso de FS diferente.

### D025 — Sobrecarga retangular, com comprimento finito em y
* **Data:** 2026-12-31
* **Motivo:** Representar sapata, edificação ou equipamento na crista, cujo efeito depende da análise 3D.
* **Escopo (escolha do usuário):** uma carga vertical e uniforme, só na crista. Ficaram fora carga na face, várias cargas e carga inclinada.
* **Como:** campos opcionais `length` e `y_center` na sobrecarga. Sem `length`, a carga continua ilimitada em y e os resultados não mudam. Colunas cortadas pela borda recebem só a parte coberta.
* **Busca:** sem `y0` informado, a cunha é centrada na carga, porque nada mais varia em y. A busca automática calcula metade da cunha, por simetria; com `y0` informado fora do centro da carga, calcula a cunha inteira.
* **Proporções do elipsoide:** opção `try_ry_ratios`, desligada por padrão, que repete a busca com `ry/rx` = 1, 2 e 4 e fica com o menor FS. Leva cerca de três vezes mais tempo. Se o mínimo cair em 1 ou 4, há um aviso.
* **Validação:** Cheng, Li e Yang (2015, NHESS 15, 2227–2240), talude de 6 m a 45° com 100 kPa em 2 m de largura, a 1 m da crista. A busca usa a opção de proporções:

| L/B | GeoLEM3D | Cheng et al. | FLAC3D |
|---|---|---|---|
| 10 | 1,315 | 1,278 | 1,26 |
| 8 | 1,351 | 1,311 | 1,30 |
| 6 | 1,356 | 1,368 | 1,33 |
| 4 | 1,433 | 1,466 | 1,41 |
| 2 | 1,629 | 1,706 | 1,60 |
| 1 | 1,804 | 2,080 | 1,71 |

* **Outras conferências:** integração numérica independente em 16 casos, com diferença de até 0,16%; carga mais longa que a cunha, igual à ilimitada.
* **Limitação das proporções:** no caso de Cheng, com L/B = 8, a proporção 1,5 deu `1.322`, contra `1.351` na opção; com L/B = 2, a proporção 0,5 deu `1.599`, contra `1.629`.
* **Carga ilimitada:** o elipsoide alongado não tende ao FS 2D (cerca de `1.15` no caso de Cheng; `1.27` com `ry/rx = 8`), porque as seções próximas das pontas são sempre menores que a central.

### D026 — Sobrecarga retangular no site e cinco proporções do elipsoide
* **Data:** 2026-12-31
* **Complementa:** D025.
* **Proporções (escolha do usuário):** a opção passa a testar `ry/rx` = 0,5, 1, 1,5, 2 e 4, porque três proporções deixavam o FS até 2% acima no caso de Cheng. Leva cerca de cinco vezes o tempo de uma busca simples. O aviso passa a valer para 0,5 e 4. Resultados que mudam na tabela da D025: L/B = 10, `1.309`; L/B = 8, `1.322`; L/B = 2, `1.599`.
* **Site:** comprimento e centro em y na seção **Sismo e sobrecarga**, desligados por padrão, e retângulo na cena 3D. Com comprimento finito, a busca ignora o `y0` da tela e centra a superfície na carga. A opção de proporções só aparece com elipsoide.
* **Arquivo:** formato `4`, em que a sobrecarga pode ter `length` e `y_center`, e os limites da busca, `try_ry_ratios`. Os formatos `1` a `3` continuam abrindo. A versão 0.11.0 recusa o formato `4`.
* **Relatório:** informa o comprimento, o centro e, se a carga estiver fora do centro da cunha, que o giro em planta não é considerado.
* **Testes:** `tests/fixtures/analises-0.11.0.json` guarda 14 análises geradas pelo código da tag `etapa-9`.

### D027 — Face do talude por pontos
* **Data:** 2026-12-31
* **Motivo:** Analisar taludes com bermas e mais de uma inclinação, como os dos casos publicados de rebaixamento rápido.
* **Como:** campo opcional `profile` no talude, com pontos `(x, z)`, trechos retos e cota constante além dos extremos. Altura, pé, base e inclinação média são calculados pelos pontos. Sem ele, o talude continua dado por altura e ângulo, e os resultados não mudam.
* **Restrições:** a face sobe ou fica horizontal no sentido +x, sem trechos verticais. A sobrecarga continua só na crista, que é o patamar mais alto.
* **Busca:** a faixa usa a altura total e a inclinação média. Em um talude com berma, o mínimo não ficou acima do de uma varredura densa.
* **Validação:** face reta dividida em pontos, igual ao talude simples; talude com berma todo submerso, equivalente ao seco com `γ' = γ − γw`.

### D028 — Rebaixamento rápido não drenado, em três estágios
* **Data:** 2026-12-31
* **Complementa:** D018, que havia descartado a análise em estágios. O modo em tensões efetivas continua disponível e é o padrão.
* **Método (escolha do usuário):** Duncan, Wright e Wong (1990), adotado pelo USACE (EM 1110-2-1902, 2003). Estágio 1: `σ'fc` e `τfc` na base das colunas, com o nível inicial. Estágio 2: resistência não drenada, interpolada conforme `Kc` entre as envoltórias de `Kc = 1` e de `Kc = Kf`. Estágio 3: resistência drenada onde ela for menor; dá o FS da análise.
* **Entradas:** modo `drawdown_staged`, com `z_water` e `z_drawdown`, e envoltória R (`c_r`, `phi_r_deg`) por solo ou camada. Solo sem `c_R` e `φ_R` é drenante nos três estágios; ao menos um deve ter.
* **Água:** níveis horizontais antes e depois. No estágio 3 e nos solos drenantes, a poropressão é a do nível final, como no exemplo do USACE.
* **Tensões não positivas:** se `σ'3` for nula ou negativa, vale a menor das duas envoltórias.
* **Talude instável no estágio 1 (`FS < 1`):** a análise é recusada, porque as tensões de adensamento ficariam acima da envoltória. A busca descarta essas superfícies e avisa.
* **Escolhas do usuário:** não combina com sismo; a sobrecarga atua nos três estágios.
* **Validação publicada, em 2D:**

| Caso | GeoLEM3D | Referência |
|---|---|---|
| USACE, apêndice G (Bishop), estágios 1, 2 e 3 | 2,20; 1,51; 1,43 | 2,20; 1,52; 1,44 |
| Pilarcitos, com busca do círculo crítico | 1,04 | 1,05 |

* **Outras conferências:** `xslope` 1.2.2, em 2D, em 8 casos com berma, camadas e sobrecarga, com diferença de até 0,15% em cada estágio; integração numérica independente, em 3D, em 8 casos, com diferença de até 0,4%.
* **Fontes:** o apêndice G foi consultado no texto do manual; a geometria da USACE veio de um exemplo do GeoStudio, e a cota da crista (110 ft) foi deduzida da inclinação média de 2,84H:1V citada no manual. A de Pilarcitos está em artigo da ISSMGE (*Rapid Drawdown Analysis using Strength Reduction*, p. 829–832). O artigo de 1990 foi consultado por meio dessas fontes; confira o original antes de citá-lo.
* **Casos fora:** Walter Bouldin e Pumped Storage, porque só foi encontrada a geometria em figura, sem coordenadas.
* **Lacuna:** não foi encontrado caso 3D publicado com esse método e superfície elipsoidal com dados completos.

### D029 — Face por pontos e três estágios no site, no arquivo e no relatório
* **Data:** 2026-12-31
* **Complementa:** D027 e D028.
* **Painel:** a face do talude tem dois modos, **Altura e ângulo** e **Por pontos (bermas)**. Os dois modos de rebaixamento ficam lado a lado na lista de poropressão; `c_R` e `φ_R` só aparecem nos três estágios e, em branco, indicam solo drenante.
* **Resultados:** FS dos três estágios e número de colunas com cada resistência. A aba **Didático** mostra, por coluna, as tensões de adensamento, `Kc` e as duas resistências.
* **Qual modo é mais conservador:** depende do solo. No talude de teste com berma, a busca deu `1.33` em tensões efetivas e `1.76` em três estágios; em Pilarcitos, com `c_R` baixo, `1.28` e `1.07`. O Exemplo 16 trata disso.
* **Arquivo:** formato `5`, em que o talude pode ter só `profile`, o modo de poropressão pode ser `drawdown_staged`, e os solos, `c_r` e `phi_r_deg`, salvos só nesse modo. Os formatos `1` a `4` continuam abrindo. A versão 0.12.0 recusa o formato `5`.
* **Testes:** `tests/fixtures/analises-0.12.0.json` guarda 14 análises geradas pelo código da tag `etapa-10`.

### D030 — Talude em canto ou em arco em planta
* **Data:** 2026-12-31
* **Motivo:** Analisar pilhas, aterros, cavas e cantos de escavação, em que a forma em planta altera o FS.
* **Escopo (escolha do usuário):** canto ou arco, convexo ou côncavo, simétrico em relação a y = 0. As outras opções estão em **Etapas futuras**, no `PIPELINE.md`.
* **Como:** campo opcional `plan` no talude, com `shape` (`corner` ou `arc`), `curvature` (`convex` ou `concave`) e `angle_deg` (30° a 180°) ou `radius` (raio da crista). A seção informada é a perpendicular à face e acompanha a forma em planta. O x da crista no eixo não muda; no canto, o pé no eixo fica mais afastado. Vale também para face por pontos.
* **Ângulo:** o do maciço no canto convexo e o do vazio no côncavo.
* **Método:** sem mudança. Por simetria, o deslizamento é no sentido -x.
* **Água:** o nível por pontos e o rebaixamento acompanham a forma em planta, como a face. O empuxo da água externa usa a inclinação do terreno na direção x.
* **Camadas:** continuam sem variação em y.
* **Sobrecarga:** deve ter comprimento em y e ficar toda na crista, já com a forma em planta.
* **Talude reto de mesma seção:** a busca calcula também o mínimo dele (campo `straight`) e avisa qual é o menor. Nos testes, o canto teve FS maior que o do talude reto; sem a comparação, o resultado seria contra a segurança. Em arco convexo suave ocorreu o contrário, com diferença de cerca de 0,3%, da ordem do erro da malha. Com sobrecarga, o talude reto recebe a mesma carga, à menor distância entre ela e a borda. O tempo da busca praticamente dobra.
* **Restrições:** superfície centrada no eixo (`y0 = 0`); arco côncavo com raio maior que a largura da face em planta.
* **Validação publicada:** cone truncado de Huang et al. (2002), com ruptura esférica contida no cone: `FS = 2.094`, contra `2.099` no Slide3 (Bishop, *2D Swept Verification* #10). O artigo dá de 2,348 a 2,361 nos métodos simplificados; a diferença também existe no Slide3 e não foi explicada. O artigo foi consultado por meio do manual; confira o original antes de citá-lo.
* **Outras conferências:** integração numérica independente em 9 casos, com água, sismo e sobrecarga, com diferença de até 0,24%; canto de 180° igual ao talude reto; talude submerso equivalente ao seco com `γ' = γ − γw`, com diferença de até 0,5%.
* **Casos descartados:** cantos de 90° e 135° de Nian et al. (2012), no mesmo manual (#8 e #9). Nas figuras, a superfície crítica fica em um dos lados do talude, e não no canto.
* **Lacuna:** não foi encontrado FS publicado para ruptura simétrica em canto com dois lados retos, nem para caso côncavo que o programa aceite.

### D031 — Canto e arco em planta no site, no arquivo e no relatório
* **Data:** 2026-12-31
* **Complementa:** D030.
* **Painel:** campo **Forma em planta** na seção **Talude**: reta, canto ou arco, convexo ou côncavo. Ao escolher canto ou arco, a superfície vai para o eixo (`y0 = 0`) e a sobrecarga passa a ter comprimento em y.
* **Resultados:** a busca mostra lado a lado o FS no eixo e o do talude reto de mesma seção. Na análise de uma só superfície, uma nota lembra que o trecho reto pode ter FS menor e indica a busca. O talude reto não é calculado nesse caso, porque a mesma superfície não seria a crítica dele.
* **Relatório:** inclui a forma em planta e o FS do talude reto. Sem busca atualizada, avisa que falta essa comparação.
* **Cena 3D:** terreno em malha, com curvas de nível. Água por pontos, rebaixamento e camadas são cortados pelo terreno em planta. O talude reto continua com o desenho anterior.
* **Arquivo:** formato `6`, em que o talude pode ter `plan`. Os formatos `1` a `5` continuam abrindo. A versão 0.13.0 recusa o formato `6`.
* **Testes:** `tests/fixtures/analises-0.13.0.json` guarda 14 análises geradas pelo código da tag `etapa-11`.

### D032 — Massas separadas fora do cálculo
* **Data:** 2027-01-01
* **Erro corrigido:** em talude íngreme, a superfície que aflora no pé volta a passar sob o terreno à frente dele. O programa somava essa segunda massa à do talude, embora as duas não se liguem, e o FS saía **contra a segurança**. Exemplo em 2D, a 60°: `2.06`, contra `1.28`.
* **Como:** nos cantos internos da seção (pé e início das subidas após bermas), confere-se se há solo acima da superfície em algum ponto da linha do canto. Sem ligação de ao menos `0,001·H`, são corpos independentes.
* **Qual massa vale:** a de maior momento motor, calculado na seção central com peso uniforme. Na análise de uma só superfície, há um aviso. Em bermas, a outra massa pode ser mais crítica; a busca a testa com outras superfícies.
* **Busca:** o FS dá um salto quando a superfície passa logo abaixo do pé, e o refino em três direções parava nesse degrau. Foi acrescentado um refino entre as superfícies que saem pelo pé, usado só quando o mínimo está ali. O arredondamento ao milímetro não atravessa o degrau.
* **Consequência:** o FS de algumas buscas diminui. Com `c' = 15 kPa`, `φ' = 25°` e 10 m, a diferença foi nula a 45°, 2% a 60° e 13% a 80°; com pouca coesão, chegou a 23% a 80°. Os exemplos do site não mudam; no Exemplo 5, a atividade com 20 m de altura passa de `1.0925` para `1.0815`.
* **Alternativa descartada:** calcular todas as massas e ficar com o menor FS. Uma lasca fina junto a uma berma passaria a definir o FS de uma superfície informada pelo usuário.

### D033 — Sismo vertical e `kh` crítico
* **Data:** 2027-01-01
* **Complementa:** D020, que não incluía `kv`.
* **Sismo vertical:** força `V = kv·(W + Q)`, positiva para baixo, na vertical da coluna. Entra na força normal e na parcela solicitante. Age também na sobrecarga, não altera a poropressão (inclusive com `ru`) nem a água externa. Aceita `kv` entre -1 e 1.
* **`kh` crítico:** valor que dá FS = 1, com `kv = λ·kh` e `λ` informado (padrão: 0). Com FS = 1, `m_α` não depende do sismo e as somas são lineares em `kh`; a solução é direta, sem iteração.
* **Busca:** opção `objective = "kh"`, que procura a superfície de menor `kh` crítico, no mesmo tempo de uma busca comum. Com canto ou arco, compara com o talude reto.
* **Sem `kh` crítico:** se o FS sem sismo for menor que 1, ou se ele não chegar a 1 com `kh < 1`, o programa informa o motivo.
* **Restrição:** não combina com o rebaixamento em três estágios (`D028`).
* **API:** campos opcionais `kv` em `/analyze`, `/search` e `/search/auto`; `critical_kh` e `kv_ratio` em `/analyze`; `objective` e `kv_ratio` em `search`.
* **Validação do `kh` crítico:** Loukidis et al. (2003), 2D, círculos pelo pé: `0.426` e `0.127`, contra `0.432` e `0.132`. O valor publicado é de Spencer; o Bishop do Slide também dá FS pouco abaixo de 1 com ele (`0.991` e `0.987`).
* **Validação do `kv`:** equivalência com `γ(1+kv)` e `kh/(1+kv)`; integração numérica independente em 3D; Sahoo e Shukla (2019), 2D, com `kh = 0,1` e `kv = 0,05` para baixo, `1.11`, contra `1.09` (ábaco) e `1.084` (Plaxis).
* **Casos descartados de Sahoo e Shukla:** com `kv` para cima, o Plaxis dá `1.034`, e um cálculo de Bishop independente, `1.17`; com `kh = 0,5`, o ábaco dá `0.844`, e esse cálculo, `0.71`. A causa não foi identificada.
* **Lacuna:** não foi encontrado caso 3D publicado com `kv` e superfície com dados completos.

### D034 — Sismo vertical e `kh` crítico no site, no arquivo e no relatório
* **Data:** 2027-01-01
* **Complementa:** D033.
* **Sentido de `kv` (escolha do usuário):** o painel recebe o módulo. O site calcula para baixo e para cima, mostra os dois valores e adota o menor FS. O sentido mais desfavorável muda com o solo: para cima no Exemplo 18, para baixo no Exemplo 1. As buscas também são feitas nos dois sentidos, o que dobra o tempo.
* **`kh` crítico:** opção à parte do sismo informado, com a relação `kv/kh`. Mostra o valor da superfície e tem busca própria. O resultado de cada busca fica na tela ao lado do da outra.
* **Código:** a escolha do sentido fica em `frontend/src/analysis/run.ts`, com testes, e vale para o cálculo no navegador e para a API.
* **Arquivo:** formato `7`, com `kv` (módulo), `critical` (`kv_ratio`) e `kh_critico`, todos opcionais. Os formatos `1` a `6` continuam abrindo. A versão 0.14.0 recusa o formato `7`.
* **Testes:** `tests/fixtures/analises-0.14.0.json` guarda 14 análises geradas pelo código da tag `etapa-12`. Uma delas é afetada pela `D032` e confere o aviso de FS diferente.

### D035 — Braço de momento no FS 3D
* **Data:** 2027-01-01
* **Erro corrigido:** o FS vinha da soma das forças, `Σ R / Σ D`, e não dos momentos em torno do eixo de rotação. Em 3D, as colunas longe do plano central têm braço menor, e ignorá-lo deixava o FS **contra a segurança**. Cheng e Yip (2007, eqs. 27 e 28) apontam o mesmo erro em Hungr (1987).
* **Como:** `FS = Σ (R·b) / Σ (D·b)`, em que `b` é o raio da seção da superfície na posição `y` da coluna. Vale também para o `kh` crítico, as buscas e os três estágios.
* **Elipsoide com `rx ≠ rz`:** não há eixo de rotação. O mesmo fator pondera as seções, e dentro de cada uma a soma é a de antes. Em 2D, três seções elípticas ficaram a até 2% de Spencer; tomar momentos em torno do centro do elipsoide levaria a diferenças de até 7%.
* **Validação publicada:**

| Caso | Antes | GeoLEM3D | Referência |
|---|---|---|---|
| Esfera em argila, `φ = 0` (Hungr et al., 1989, ex. 1) | 1,469 | 1,402 | 1,402 (exata) |
| Talude de 60°, `ry/rx = 0,66` (Hungr et al., 1989, ex. 2) | 1,268 | 1,250 | 1,25 (analítica); 1,23 (CLARA) |
| O mesmo, com a superfície do GeoStudio (item 3.2) | 1,280 | 1,260 | 1,262 (SLOPE3D); 1,251 (PLAXIS-LE) |
| ACADS 1(c), busca | 1,523 | 1,515 | 1,519 (Slide3); 1,51 (Scoops3D) |
| ACADS 1(d), busca | 1,097 | 1,092 | 1,093 (Slide3); 1,09 (Scoops3D) |
| Cheng et al. (2015), L/B de 1 a 10 | até 5,5% | até 2,7% | FLAC3D |

* **Por que não foi notado antes:** as integrações independentes das etapas anteriores usavam a mesma soma de forças. Foram corrigidas, e todas conferem com o núcleo.
* **Consequência:** o FS 3D diminui de 0,1% a 2,6% nos exemplos do site e até 6% em um caso de teste com solo fraco. Os casos 2D com superfície circular não mudam. Sem o braço, as análises salvas pelas versões 0.9.0 a 0.14.0 dão o FS do arquivo, o que mostra que nada mais mudou.
* **Valores anteriores:** os FS 3D citados nas decisões D016 a D034 são anteriores a esta correção; os atuais estão em `EXEMPLOS_ACADEMICOS.md` e no `ESTADO.md`.
* **Site:** a aba **Didático** mostra o braço e os momentos. Ao abrir um arquivo anterior à versão 0.16.0, o aviso de FS diferente explica a causa.

### D036 — Escopo da Etapa 14 e referências do caso com camada fraca
* **Data:** 2027-01-01
* **Escopo (escolha do usuário):** superfície cortada por camada fraca ou topo rochoso. As opções não escolhidas estão em **Etapas futuras**, no `PIPELINE.md`.
* **Referência 2D:** Fredlund e Krahn (1977), com a camada fraca entre as cotas 15 e 16 ft (manual do Slide, problema 22), coerente com a figura 8 do artigo original. Um cálculo à parte deu `1.380` (seco), `1.121` (`ru = 0,25`) e `1.240` (nível d'água), contra `1.377`, `1.124` e `1.248`.
* **Referência 3D:** Lam e Fredlund (1993) e Hungr et al. (1989), Bishop, com o volume da cunha informado. A cota da camada não é dada no texto; na figura 17 de Lam e Fredlund, a base está a cerca de 17 ft. Com 17 ft e camada de 1 ft, o cálculo à parte deu `1.608` (seco) e `1.512` (nível d'água), contra `1.607` e `1.511` (Lam e Fredlund) e `1.62` e `1.54` (Hungr et al.).
* **Limitação do método:** segundo Hungr et al. (1989), é adequado quando a parte fraca é pouco inclinada; com grande resistência interna e superfície muito distante da circular, pode subestimar o FS.
* **Zhang (1988):** o artigo original não foi encontrado. Os dados vêm de Lam e Fredlund (1993) e de Hungr et al. (1989), que o citam como Xing (1988).

### D037 — Superfície cortada por camada fraca ou topo rochoso
* **Data:** 2027-01-01
* **Motivo:** a superfície atravessava a camada fraca ou a rocha, em vez de segui-la, e o FS podia ficar contra a segurança.
* **Como:** campo opcional `bedrock`, com `z_top` ou `top_profile` (pontos `(x, z)`, sem variação em y). Onde a esfera ou o elipsoide passaria abaixo desse limite, a base o acompanha, com a resistência do solo logo acima. Para uma camada fraca, o limite é a base dela.
* **Equação:** continua `FS = Σ (R·b) / Σ (D·b)`. No trecho cortado, `b = (z0 − z_base) / cos α`. O momento da força normal, que só é nulo em superfície de revolução, se cancela com parte do momento das cargas verticais, porque o método de Bishop obtém a normal pelo equilíbrio vertical. Por isso, o `kh` crítico continua com solução direta.
* **Colunas:** as que ficam sobre a linha de corte, a saída da cunha ou a mudança de camada na base são divididas nessa linha. Sem isso, o FS oscilava até 5% com a malha; com a divisão, até 0,6% nos casos testados. O refino de borda não se aplica.
* **Massas separadas (`D032`):** a rocha na cota do pé, ou que aflora, também separa as massas.
* **Busca:** mesma varredura, com um refino final por simplex (Nelder e Mead), porque os passos fixos paravam até 2% acima do mínimo. Leva de duas a três vezes o tempo de uma busca comum. Com solo mais fino que `0,1·H` sobre a rocha, a espessura mínima passa a 90% dele.
* **Combinações:** camadas, água, sismo, `kh` crítico, sobrecarga, três estágios e forma em planta (nesta, só com limite horizontal).
* **Validação publicada (Bishop):**

| Caso | GeoLEM3D | Referência |
|---|---|---|
| Fredlund e Krahn (1977), 2D: seco; `ru = 0,25`; nível d'água | 1,377; 1,118; 1,237 | 1,377; 1,124; 1,248 |
| Lam e Fredlund (1993), 3D: seco; nível d'água | 1,606; 1,511 | 1,607; 1,511 |
| Hungr et al. (1989), 3D: seco; nível d'água | 1,606; 1,511 | 1,62; 1,54 |

* **Ressalva do caso 3D:** a cota da camada (base a 3 ft do pé) foi lida em figura, e o semieixo `ry` foi obtido do volume publicado.
* **Outras conferências:** integração numérica independente, com o momento da normal explícito, em 10 casos 3D com limite horizontal e inclinado, água, sismo, sobrecarga e camadas, até 0,4%; Spencer, em 2D, com limite inclinado de 0° a 15°, até 2%.
* **Limite íngreme:** acima de 15°, o método subestima o FS: cerca de 6% a 20° e 14% a 25°, no caso mais desfavorável testado. O programa avisa.
* **Forma da superfície:** o corte cria superfícies que a esfera não representa, mais largas e rasas. Por isso, o FS da busca pode ser menor com rocha do que sem ela.
* **Sem limite inferior:** 77 análises, com valores por coluna, e 16 buscas idênticas às da 14.1.

### D038 — Limite inferior no site, no arquivo e no relatório
* **Data:** 2027-01-01
* **Complementa:** D037.
* **Painel:** seção **Topo rochoso ou camada fraca**, desligada por padrão, com limite horizontal ou por pontos. Ao escolher canto ou arco em planta, o limite por pontos passa a horizontal, na menor cota.
* **Camada fraca:** é informada em **Multicamadas**, e o limite fica na base dela. Não há um campo próprio de resistência no corte, para não haver duas fontes para o mesmo dado.
* **Resultados:** número de colunas no limite inferior; na aba **Didático**, indicação de onde está a base de cada coluna.
* **Cena 3D:** rocha em cinza, com as camadas cortadas no limite; a superfície de ruptura acompanha o limite.
* **Arquivo:** formato `8`, com `bedrock` opcional. Os formatos `1` a `7` continuam abrindo. A versão 0.16.0 recusa o formato `8`.
* **Roteiro 19:** com solo resistente abaixo da camada fraca e sem o limite, o FS seria 2,078, contra 1,601 com ele.
* **Testes:** `tests/fixtures/analises-0.16.0.json` guarda 14 análises geradas pelo código da subetapa 14.3.

### D039 — Trinca de tração na crista
* **Data:** 2027-01-01
* **Escopo (escolha do usuário):** trinca de tração, lacuna que não estava registrada entre as limitações. As opções não escolhidas estão em **Etapas futuras**, no `PIPELINE.md`.
* **Motivo:** em solo coesivo, a superfície que vai até o terreno mobiliza resistência em uma região tracionada, e o FS fica contra a segurança.
* **Como:** campo opcional `tension_crack` na API (`crack` no núcleo), com `depth`, `water` (0 a 1) e `gamma_water`. A superfície termina na cota do fundo da trinca (crista − profundidade), e o solo além dela sai do cálculo, com o peso e a sobrecarga sobre ele.
* **Forma em 3D:** a parede segue a curva de nível da superfície nessa cota. Vale também nas laterais que chegam à parte alta da face, onde a trinca é mais rasa: o fundo tem uma só cota, como a linha de trinca do GeoStudio. Parar só sob o patamar da crista criaria uma parede artificial ao longo da borda.
* **Profundidade calculada:** sem `depth`, `2c'/(γ·√Ka)`, com o solo da crista. O valor é recusado se a trinca alcançar a altura do talude ou o limite inferior sob a crista, e solo sem coesão exige valor informado. Se a trinca atravessar outra camada, há um aviso.
* **Água:** altura em fração da profundidade local da trinca. Empuxo de `0,5·γw·h²` por metro em y, a `h/3` do fundo, somado ao momento motor. Independe do nível d'água do talude. A componente em x não depende da direção da parede em planta.
* **Equação:** `D = (W + Pw + Q + V)·sen α_x − Hw + S + T`, com `T = E·(z0 − z_E)/r`. O empuxo é horizontal e não entra na força normal de Bishop. O `kh` crítico continua com solução direta.
* **Colunas:** divididas na parede da trinca, como no limite inferior (`D037`), sem o refino de borda.
* **Busca:** a profundidade fica fixa. Usa o refino final por simplex, sem o qual o FS ficava até 0,6% acima do mínimo; com ele, até 0,4% nos 6 casos testados. Leva cerca de duas a três vezes o tempo de uma busca comum.
* **Combinações:** camadas, água, sismo, `kh` crítico, sobrecarga, limite inferior e forma em planta. Não combina com o rebaixamento em três estágios.
* **Alternativa descartada:** procurar a profundidade crítica na busca, que acrescentaria uma variável e exigiria limitar a profundidade por outro critério.

### D040 — Validação da trinca de tração
* **Data:** 2027-01-01
* **Referência:** ACADS 1(b) (Giam e Donald, 1989), com a geometria e os parâmetros do manual do GeoStudio (item 2.2): 10 m, 2H:1V, `c' = 32 kPa`, `φ' = 10°`, `γ = 20 kN/m³` e trinca de cerca de 3,6 m. Foi usado 3,64 m; a fórmula do manual dá 3,81 m, com efeito de 0,003 no FS.
* **Resultados em 2D, com busca:**

| Condição | GeoLEM3D | Publicado (Bishop) |
|---|---|---|
| Trinca cheia | 1,593 | 1,596 (Slide) |
| Trinca seca | 1,659 | — |
| Sem trinca | 1,681 | — |

* **Divergência entre as fontes:** o GeoStudio dá 1,664, e a ACADS, de 1,65 a 1,70. O manual do GeoStudio descreve a trinca como cheia, mas o valor dele coincide com o do cálculo seco. A causa não foi confirmada.
* **Outras conferências:** `xslope` 1.2.2, em 2D, em 9 casos com água, sismo, sobrecarga e camadas, até 0,01%. Com sismo e sobrecarga juntos, a diferença é de 0,6%, porque o `xslope` não aplica o sismo à sobrecarga (`D020`); sem essa parcela, os dois coincidem. Integração independente em 3D, em 11 casos, até 0,04%.
* **Efeito em 3D:** com a trinca cheia, o FS da busca cai 6% no talude do ACADS 1(b), 10% a 45° (`c' = 15 kPa`, `φ' = 25°`) e 19% a 60° (`c' = 20 kPa`, `φ' = 20°`).
* **Lacuna:** não foi encontrado caso 3D publicado com trinca e geometria completa.

### D041 — Trinca de tração no site, no arquivo e no relatório
* **Data:** 2027-01-01
* **Complementa:** D039 e D040.
* **Painel:** seção **Trinca de tração**, desligada por padrão. Profundidade calculada, com o valor à vista, ou informada; água em porcentagem da profundidade.
* **Por que desligada:** manter os resultados dos arquivos e exemplos anteriores. Em solo coesivo sem trinca, o relatório lembra que ela pode reduzir o FS.
* **Resultados:** profundidade usada e cota do fundo. Na aba **Didático**, a equação do empuxo, a parcela `T` e a indicação das colunas junto à parede.
* **Cena 3D:** a superfície termina no fundo da trinca, e a parede aparece em rosa, com a parte com água em azul.
* **Arquivo:** formato `9`, com `tension_crack` opcional (`water` e, se informada, `depth`). Os formatos `1` a `8` continuam abrindo. A versão 0.17.0 recusa o formato `9`.
* **Profundidade mais desfavorável:** no ACADS 1(b), em 3D e com trinca seca, a busca dá 1,871, 1,854, 1,854, 1,864 e 1,916 para 1, 2, 3, 3,64 e 5 m. Uma trinca funda e seca também retira peso da parte alta da cunha. O Exemplo 20 trata disso; com ela cheia, o FS só diminui nessa faixa.
* **Testes:** `tests/fixtures/analises-0.17.0.json` guarda 14 análises geradas pelo código da tag `etapa-14`.

### D042 — Direção de deslizamento e sismo em qualquer direção
* **Data:** 2027-01-01
* **Escopo (escolha do usuário):** direção de deslizamento, com o método de Bishop. As opções não escolhidas estão em **Etapas futuras**, no `PIPELINE.md`.
* **Motivo:** o método supunha deslizamento sempre no sentido -x. Com sismo oblíquo ou transversal, a massa se desvia. O uso principal é a retroanálise; em talude reto, o sismo no sentido da descida continua sendo o mais desfavorável.
* **Hipótese:** todas as colunas deslizam na mesma direção em planta, que é uma incógnita, como em Cheng e Yip (2007) e Wan et al. (2018). A rotação em torno do eixo vertical não é verificada.
* **Equação do FS:** a mesma, `FS = Σ (R·b) / Σ (D·b)`, com `α` medido na direção de deslizamento `a` e `b = (z0 − z_base) / cos α`, como na `D037`. Sismo: `Ms·cos(θe − a)`; empuxo da água externa: `Mw·cos a`.
* **Equação da direção:** momento transversal nulo, `Σ (z0 − z_base)·(V − R·sen α / FS)·dz/dp = Σ [Ms·sen(θe − a) + Mw·sen a]`, com `dz/dp` igual à declividade da base na perpendicular ao deslizamento.
* **Solução:** Newton com duas incógnitas e partidas alternativas. Em 1.689 casos aleatórios, todos convergiram, em até 12 iterações.
* **API:** `kh_angle_deg` (de -90° a 90°, da descida do talude para +y) e `sliding_direction`, que pede a direção sem sismo oblíquo. A resposta traz `direction_deg`.
* **Por que `sliding_direction` vem desligada:** manter o FS dos arquivos salvos com carga descentrada. O efeito dessa carga foi pequeno nos casos testados, com duas superfícies fixas: FS com diferença menor que 1% e direção de até 3,6°.
* **Busca:** com sismo oblíquo, calcula a cunha inteira, porque as duas metades deixam de ser iguais. Levou cerca de 5 s, contra 3 s com sismo frontal (Python local). O FS ficou até 0,5% acima do de um refino contínuo com malha fina, tanto com sismo oblíquo quanto frontal.
* **Combina com:** camadas, água, `ru`, `kv` e sobrecarga.
* **Combinações recusadas:** `rx ≠ rz` (sem eixo de rotação, `D035`), limite inferior, trinca, canto ou arco em planta, três estágios e `kh` crítico.

### D043 — Validação da direção de deslizamento
* **Data:** 2027-01-01
* **Referência:** Wan, Gao e Zhang (2018, *Mathematical Problems in Engineering*, 2381370), Spencer 3D simplificado.
* **Exemplo 1 (Bishop, sem sismo):** com o centro e os raios publicados, 8 superfícies com diferença de até 0,2%. A nota das tabelas diz `Ry = Rx`, mas os valores só fazem sentido com `Rz = Rx`, e é com essa leitura que o FS coincide.
* **Exemplo 4 (talude 2H:1V de 12,2 m, com sismo oblíquo):** o artigo só dá `F/F0` e a direção, em gráficos, e não informa a superfície nem `Ry`.

| `kh` | `θe` | `F/F0` | Publicado | Direção | Publicada |
|---|---|---|---|---|---|
| 0,1 | 45° | 1,053 | 1,047 | 8,9° | 9,4° |
| 0,1 | 90° | 1,207 | 1,200 | 14,4° | 15,2° |
| 0,2 | 45° | 1,075 | 1,073 | 15,5° | 16,5° |
| 0,2 | 90° | 1,347 | 1,335 | 27,3° | 29,2° |
| 0,3 | 45° | 1,091 | 1,088 | 20,2° | 21,3° |
| 0,3 | 90° | 1,430 | 1,405 | 37,6° | 40,8° |

* **Ressalva:** `Ry = 30 m` é uma **dedução**, e não um dado do artigo. Com ele, o FS do Exemplo 3 (mesmo talude, sem sismo) dá 2,196 em um cálculo de Spencer à parte, contra 2,199; com 50 m, daria 2,137. As superfícies críticas vieram de uma busca à parte, com `rx = rz`.
* **Origem da diferença:** com as mesmas hipóteses, o cálculo de Spencer à parte ficou a até 0,5% em `F/F0` e 1,1° na direção. O restante é a diferença entre os métodos.
* **Integração independente:** 9 casos em 3D, com a normal e os momentos de todas as forças explícitos e outro polo, com água, `ru`, `kv`, camadas e carga descentrada: FS até 0,3% e direção até 0,1°.
* **Sem sismo oblíquo:** 123 análises, com valores por coluna, e 18 buscas idênticas às da tag `etapa-15`.
* **Lacuna:** não foi encontrado caso publicado com carga descentrada nem com a superfície crítica sob sismo oblíquo.

### D044 — Sismo oblíquo e direção de deslizamento no site, no arquivo e no relatório
* **Data:** 2027-01-01
* **Complementa:** D042 e D043. Na equação da direção (`D042`), `V` é a carga vertical total da coluna; na aba **Didático**, ela aparece como `P`, porque ali `V` é o sismo vertical.
* **Painel:** o sismo recebe o ângulo em planta (0° a 90°) e o lado (+y ou −y). Com carga de comprimento finito, há a opção **Calcular a direção de deslizamento**, desligada por padrão.
* **Comparação com o sentido da descida:** com sismo oblíquo, o site calcula também o FS com o mesmo `kh` a 0°, na mesma superfície, e diz qual é o mais desfavorável. Sem isso, um FS maior com sismo oblíquo poderia ser adotado em projeto, contra a segurança.
* **`kh` crítico:** continua com o sismo no sentido da descida, mesmo que haja ângulo informado; o painel avisa.
* **Resultados:** direção de deslizamento na análise e em cada superfície da busca. Na aba **Didático**, as equações e a inclinação `α` na direção de deslizamento.
* **Cena 3D:** a seta do sismo segue o ângulo, e uma seta rosa mostra a direção de deslizamento.
* **Correção na cena:** as setas de resistência não acompanhavam a base da coluna. Agora são tangentes a ela e opostas ao deslizamento. Só o desenho mudou.
* **Arquivo:** formato `10`, com `kh_angle_deg` e `sliding_direction`, opcionais. Os formatos `1` a `9` continuam abrindo. A versão 0.18.0 recusa o formato `10`.
* **Testes:** `tests/fixtures/analises-0.18.0.json` guarda 14 análises geradas pelo código da tag `etapa-15`.

### D045 — Escopo da Etapa 17 e referências do método de Spencer
* **Data:** 2027-01-01
* **Escopo (escolha do usuário):** método de Spencer em 3D. As opções não escolhidas estão em **Etapas futuras**, no `PIPELINE.md`.
* **Motivo:** com base fraca e íngreme, o método de Bishop subestima o FS (`D037`), e com `rx ≠ rz` ele é aproximado (`D035`).
* **Referências 2D:** Fredlund e Krahn (1977), homogêneo e com camada fraca, e ACADS 2(b) (barragem de Talbingo, círculo dado), pelo manual do Slide2 (problemas 21, 22 e 6). Talbingo distingue os métodos: `2.208` por Bishop e `2.292` por Spencer.
* **Referência 3D:** Zhang (1988), com a superfície e os solos informados em artigo de 2024 (NHESS, 24, 1741–1756). O original não foi consultado.
* **Lacuna:** não foi encontrado caso 3D publicado com base íngreme. Essa parte depende de integração numérica independente.
* **Opção descartada:** ruptura em um dos lados de um canto. O ganho, antes registrado como alto, foi quase nulo nos casos testados (ver `PIPELINE.md`).

### D046 — Método de Spencer no núcleo e nas buscas
* **Data:** 2027-01-01
* **Hipótese:** a resultante das forças entre colunas tem a mesma inclinação `δ` em toda a cunha, no plano do deslizamento (-x). `δ` é uma incógnita, junto com o FS.
* **Equilíbrio:** vertical e no sentido do deslizamento em cada coluna; soma das forças horizontais e dos momentos nula na cunha. O equilíbrio transversal não é verificado. Como há equilíbrio de forças, o resultado não depende do ponto em torno do qual se tomam os momentos, e a superfície não precisa ter eixo de rotação.
* **Solução:** para cada `tan δ`, calcula-se o FS que equilibra os momentos; a solução é a inclinação em que as forças também se equilibram. `tan δ` parte de zero, em passos, e um salto do FS entre passos é tratado como troca de raiz. Valores negativos só entram depois de `tan δ = 1`.
* **Sem solução:** em talude íngreme com solo coesivo, a tração na base junto à crista pode impedir a solução. O programa informa o motivo, sugere a trinca de tração e **não troca de método**. O `xslope` também não encontrou solução em 2D nos círculos do teste, e, com trinca, os dois encontraram.
* **Casos aleatórios:** de 1.347 superfícies com FS de Bishop, 92% têm solução. As demais são, em geral, solo com `φ' = 0` ou superfície quase vertical nas pontas.
* **Aviso:** normal efetiva negativa em mais de 10% da área da base.
* **API:** campo `method` (`bishop`, o padrão, ou `spencer`) em `/analyze`, `/search` e `/search/auto`. A resposta traz `fs_bishop`, da mesma superfície, e `side_force_deg` (`δ`).
* **Busca:** varredura com Bishop, para escolher as regiões, e refino e comparação final com Spencer. Em 12 casos, deu o mesmo resultado da busca feita toda com Spencer. Levou de 1 a 2,3 vezes o tempo da busca com Bishop. Há um aviso se superfícies sem solução de Spencer tiverem FS de Bishop menor que o mínimo encontrado.
* **Combina com:** camadas, água, `ru`, sismo frontal, `kv`, sobrecarga, limite inferior, trinca, canto ou arco em planta e `rx ≠ rz`.
* **Combinações recusadas:** sismo oblíquo ou direção calculada, três estágios e `kh` crítico.
* **Validação publicada (Spencer):**

| Caso | GeoLEM3D | Referência |
|---|---|---|
| Fredlund e Krahn (1977), 2D: seco; `ru = 0,25`; nível d'água | 2,072; 1,757; 1,827 | 2,073; 1,761; 1,830 |
| O mesmo, com camada fraca | 1,380; 1,122; 1,242 | 1,373; 1,118; 1,245 |
| ACADS 2(b), Talbingo, 2D | 2,279 | 2,292 |
| Zhang (1988), 3D | 2,146 | 2,122 |

* **Ressalva de Talbingo:** o programa não aceita a descida após a crista nem o trecho em balanço do núcleo junto a ela. Um cálculo à parte com a descida deu `2.290`; com crista horizontal, `2.277`.
* **Outras conferências:** `xslope` 1.2.2, em 2D, em 10 casos com água, sismo, sobrecarga e trinca, até 0,15% no FS e 0,15° em `δ`; integração numérica independente, em 3D, em 10 casos com `rx ≠ rz`, base de até 28°, água, sismo, sobrecarga e trinca, até 0,4%.
* **Diferença em relação a Bishop**, em talude 2H:1V de 12,2 m, com camada de 30 cm (`c' = 0`, `φ' = 10°`) sobre rocha inclinada, em buscas com esfera:

| Inclinação da rocha | Bishop | Spencer | Diferença |
|---|---|---|---|
| 0° | 1,612 | 1,617 | +0,3% |
| 10° | 1,459 | 1,456 | −0,2% |
| 15° | 1,178 | 1,187 | +0,7% |
| 20° | 0,900 | 0,969 | +7,6% |
| 25° | 0,778 | 0,891 | +14,5% |
| 30° | 0,912 | 1,207 | +32,3% |

* **Elipsoide com `rx ≠ rz`:** em seis buscas, o FS de Bishop ficou de 0,7% abaixo a 1,1% acima do de Spencer. A aproximação da `D035` tem, portanto, efeito pequeno. A estimativa de 2% a 3%, feita na escolha do escopo, usava outra formulação de Bishop, com momentos em torno do centro, e não vale para o programa.
* **Sem `method`:** 57 análises, com valores por coluna, e 10 buscas idênticas às da tag `etapa-16`.

### D047 — Método de Spencer no site, no arquivo e no relatório
* **Data:** 2027-01-01
* **Complementa:** D045 e D046.
* **Painel:** seção **Método de cálculo**, com Bishop simplificado (padrão) ou Spencer. Com Bishop e limite inferior acima de 15°, o aviso passa a indicar a comparação com Spencer.
* **Resultados:** FS de Spencer e de Bishop lado a lado, na mesma superfície, e a inclinação `δ`. A tabela da busca traz os dois valores.
* **Aba Didático:** equações de Spencer, com a normal, a força horizontal externa e a força entre colunas de cada coluna, e o FS pelos momentos e pelas forças.
* **`kh` crítico:** continua pelo método de Bishop, mesmo com Spencer escolhido; o painel e o relatório informam isso.
* **Comparação sem solução:** se o caso sem sismo ou o anterior ao rebaixamento não tiver solução de Spencer, o resultado principal é mantido, com um aviso.
* **Arquivo:** formato `11`, com `method` opcional nas entradas e `fs_bishop` no resultado. Os formatos `1` a `10` continuam abrindo. A versão 0.19.0 recusa o formato `11`.
* **Roteiro 22:** caso didático, e não publicado, com camada fraca sobre rocha a 20°. Nas buscas com Spencer, o FS variou até 0,2% entre o Python local e o do navegador, porque muitas superfícies têm FS quase igual. Por isso, o roteiro dá esses valores com duas casas.
* **Testes:** `tests/fixtures/analises-0.19.0.json` guarda 14 análises geradas pelo código da tag `etapa-16`.

### D048 — Escopo da Etapa 18 e referência do `kh` crítico por Spencer
* **Data:** 2027-01-01
* **Escopo (escolha do usuário):** `kh` crítico pelo método de Spencer. As opções não escolhidas estão em **Etapas futuras**, no `PIPELINE.md`.
* **Motivo:** com base fraca e inclinada, o `kh` crítico de Bishop fica abaixo do de Spencer, e a combinação era recusada (`D046`).
* **Referência:** Loukidis et al. (2003), pelo manual do Slide2 (problema 62): com o `kh` publicado (0,432 e 0,132) e círculo pelo pé, o Spencer do Slide dá FS de 1,001 nos dois casos. O artigo original não foi consultado.
* **Lacuna:** não foi encontrado `kh` crítico publicado com camada fraca sobre rocha inclinada.

### D049 — `kh` crítico pelo método de Spencer no núcleo e na busca
* **Data:** 2027-01-01
* **Complementa:** D033 e D046.
* **Solução:** com FS = 1 e `tan δ` fixo, as somas de forças e de momentos são lineares em `kh`. O equilíbrio de momentos dá `kh` direto, e resta procurar o `tan δ` que equilibra as forças, na mesma ordem da `D046`.
* **Conferência embutida:** o sistema pode ter outras raízes. Por isso, o FS é recalculado com o `kh` encontrado, e a superfície é recusada se ele não der 1. Em 856 superfícies aleatórias, isso ocorreu em 12.
* **Sem solução:** o programa informa o motivo e o valor de Bishop, e **não troca de método**.
* **Inclinação contrária:** se `δ` for menor que −5° e o resultado diferir do de Bishop em mais de 1%, há um aviso, também no FS de Spencer. Na busca do `kh` crítico, essas superfícies não podem definir o mínimo. A busca do FS não mudou, só ganhou o aviso.
* **Busca:** varredura com Bishop e refino com Spencer. Levou de 1 a 2,2 vezes o tempo da busca com Bishop.
* **API:** `critical_kh` e `objective = "kh"` passam a aceitar `method = "spencer"`. A resposta traz `kh_bishop`, da mesma superfície, e, na análise, `method`, `side_force_deg` e `warnings`.
* **Combinações ainda recusadas:** sismo oblíquo ou direção calculada e três estágios.
* **Validação:** Loukidis et al. (2003), 2D, `0.431` e `0.132`, contra `0.432` e `0.132` (Bishop: `0.424` e `0.125`, com o mesmo refino contínuo); integração numérica independente, em 3D, em 8 casos com `kv`, água, sobrecarga, trinca e rocha inclinada, até 0,001 em `kh`.
* **Diferença em relação a Bishop**, em buscas com esfera e `kv = 0`:

| Caso | Bishop | Spencer | Diferença |
|---|---|---|---|
| Exemplo 18 (Loukidis et al., seco) | 0,464 | 0,469 | +1% |
| Talude padrão (10 m, 45°) | 0,281 | 0,282 | +0,1% |
| 60°, `c' = 20 kPa`, `φ' = 20°`, com trinca | 0,115 | 0,110 | −4% |
| Camada fraca sobre rocha a 10° | 0,123 | 0,134 | +10% |
| Camada fraca sobre rocha a 15° | 0,048 | 0,061 | +27% |

* **Achado na busca por Bishop:** no talude de 60° acima, sem trinca, a busca do `kh` crítico parou em `0.221`, e uma varredura densa encontrou `0.193`, em superfície que passa logo abaixo do pé. Vem da Etapa 13 e não foi alterada aqui, para manter os resultados anteriores. Está em **Etapas futuras**.

### D050 — `kh` crítico por Spencer no site, no arquivo e no relatório
* **Data:** 2027-01-01
* **Complementa:** D048 e D049. **Substitui:** a parte da D047 que mantinha o `kh` crítico sempre por Bishop.
* **Método:** o `kh` crítico, da superfície e da busca, segue o método escolhido em **Método de cálculo**.
* **Resultados:** com Spencer, aparecem também o `kh` de Bishop da mesma superfície e a inclinação `δ`. A tabela da busca e o relatório trazem os dois valores.
* **`kv` nos dois sentidos:** se um deles não tiver solução de Spencer, vale o outro, com um aviso que dá o valor de Bishop do sentido sem solução.
* **FS sem sismo sem solução:** não impede o cálculo do `kh` crítico; o pedido leva o sismo informado, com o qual o FS já foi calculado.
* **Arquivo:** formato `12`, com `kh_bishop` opcional no resultado. Os formatos `1` a `11` continuam abrindo. Nos arquivos até o `11`, com Spencer, o `kh` crítico salvo é comparado com o de Bishop, e um aviso explica a mudança. A versão 0.20.0 recusa o formato `12`.
* **Roteiros:** o Exemplo 18 traz os dois métodos ao lado do valor publicado. O Exemplo 23 é didático, e não publicado: com `kh = 0,05`, Bishop dá FS de 0,996, e Spencer, 1,029.
* **Testes:** `tests/fixtures/analises-0.20.0.json` guarda 14 análises geradas pelo código da tag `etapa-17`.

### D051 — Cena 3D: terreno até além da cunha e todas as colunas
* **Data:** 2027-01-01
* **Erro corrigido (apontado pelo usuário):** o terreno era desenhado só até 16 m atrás da crista. No Exemplo 23, a cunha vai 27 m além dela, e as colunas finais apareciam no vazio. Só o desenho estava errado: no cálculo, o patamar da crista é ilimitado.
* **Como:** as bordas passam da cunha, com folga de 2 m ou 5% do comprimento dela, e o fundo fica abaixo da coluna mais profunda. Camadas, rocha, água e câmera acompanham. Se a cunha já couber, as bordas não mudam; dos 21 exemplos, só mudam as do 18 e do 23.
* **Colunas:** com mais de 450, a cena desenhava só parte delas, e a cunha parecia feita de lamelas soltas. Agora desenha todas até 20.000, em uma só malha gráfica; acima disso, a legenda informa a proporção.
* **Visibilidade:** as setas de força e a coluna selecionada aparecem mesmo atrás das outras colunas.
* **Testes:** `npm test` confere que o terreno contém a cunha nos 21 exemplos.

### D052 — Escopo da Etapa 19 e referência da busca com sismo
* **Data:** 2027-01-02
* **Escopo (escolha do usuário):** corrigir a busca do `kh` crítico em talude íngreme (`D049`) e a do FS com sismo, que tem o mesmo problema. As opções não escolhidas estão em **Etapas futuras**, no `PIPELINE.md`.
* **Motivo:** o valor da busca podia ficar acima do mínimo, contra a segurança.
* **Referência:** Michalowski e Martel (2011, *J. Geotech. Geoenviron. Eng.*, 137(2), 183–189), análise limite em 3D com sismo e largura da ruptura limitada, com superfície pelo pé. O exemplo resolvido é de 45°; o ábaco de 60° cobre o talude da `D049`.

### D053 — Busca entre o pé e a crista e malha do `kh` crítico
* **Data:** 2027-01-02
* **Complementa:** D017, D032 e D033. **Corrige:** o achado da D049.
* **Causas:** a busca parava em superfícies que saem na face, logo acima do pé, e o refino pelo pé (`D032`) só era usado se já houvesse massa separada. Em taludes mais íngremes, ele era usado, mas parava cedo: o mínimo fica em um vale estreito e inclinado no plano (x0, z0).
* **Como:** se algum mínimo local aflorar a até `0,1·H` do pé, a busca testa também as superfícies que vão do pé a um ponto do patamar da crista. As variáveis são o recuo desse ponto e a cota do centro. Vale para Bishop e Spencer, com todas as combinações.
* **Superfícies muito maiores que a cunha:** ficam fora desse refino. A malha cobre toda a projeção da superfície, e sobrariam poucas colunas. Sem essa regra, em um talude de 75° com nível d'água, o FS caía para 0,965, contra 1,08 com malha fina.
* **Malha (escolha do usuário):** só a busca do `kh` crítico passa a usar malha mais fina, com o dobro de colunas na conferência e até 160 divisões. No FS, a malha não muda.
* **Comparação com uma otimização à parte**, na mesma formulação, em 100 casos (10 m, 30° a 80°, cinco solos), com as superfícies recalculadas em malha fina. Diferença do valor informado pela busca em relação ao menor valor conhecido:

| Busca | Casos | Antes: acima da meta; maior diferença | Depois |
|---|---|---|---|
| `kh` crítico (meta: 0,005) | 20 | 1; 0,028 | 0; 0,003 |
| FS com sismo (meta: 1%) | 50 | 5; 6,5% | 1; 1,4% |
| FS sem sismo (meta: 1%) | 25 | 1; 1,5% | 0; 0,6% |

* **Casos sem `kh` crítico:** os outros cinco têm FS menor que 1 sem sismo.
* **Talude da D049:** o `kh` crítico passa de 0,221 para 0,195; o menor valor conhecido é 0,193.
* **Michalowski e Martel (2011):** com a largura fixada em 2H, só no teste, 1,42 no exemplo de 45°, contra 1,42; a 60°, `F/tan φ` de 2,76, contra cerca de 2,7, lido no ábaco.
* **Consequência:** nos exemplos do site, o FS da busca diminui até 1,5% (Exemplo 15, com a berma a 8 m). No talude padrão, passa de 1,4775 para 1,4693. O `kh` crítico muda até 0,002, para mais ou para menos, por causa da malha. Os valores de buscas citados nas decisões anteriores não foram atualizados; os atuais estão em `EXEMPLOS_ACADEMICOS.md`.
* **Duas malhas:** ao informar o `kh` crítico na busca do FS, o resultado pode ficar até 1% diferente de 1 (no talude padrão, 0,991). Com malha fina, a mesma superfície dá 0,997.
* **Sem mudança:** o cálculo de uma só superfície. Só `backend/search.py` foi alterado no núcleo.
* **Tempo:** com os dois programas no mesmo computador, as buscas ficaram até cerca de duas vezes mais lentas.

### D054 — Site, roteiro e tabela da busca
* **Data:** 2027-01-02
* **Roteiro 24:** é o talude de 60° da D049, comparado com Michalowski e Martel (2011). O site não limita a largura da ruptura, e por isso a tabela informa a largura da cunha de cada caso.
* **Tabela da busca:** dois refinos podem chegar à mesma superfície; ela passa a aparecer uma só vez.
* **Malha no painel:** as setas dos campos `nx` e `ny` vão até 160, porque **Aplicar** traz a malha da busca do `kh` crítico. Um valor maior ainda pode ser digitado.
* **Arquivo JSON:** sem mudança de formato, porque ele não guarda o resultado da busca.

### D055 — Escopo da Etapa 20 e estimativas das opções
* **Data:** 2027-01-02
* **Escopo (escolha do usuário):** limitar a largura da ruptura na busca. As opções não escolhidas estão em **Etapas futuras**, no `PIPELINE.md`, com as estimativas atualizadas.
* **Correção:** o `PIPELINE.md` dizia que o FS sem limite de largura é a favor da segurança. Isso só vale para rupturas estreitas, em geral com B de até 1,5 a 2·H. A busca com esfera usa a largura da própria esfera, e uma ruptura mais larga tem FS menor: 4% a 8% com B = 5·H, em quatro taludes de 45° a 75°.
* **Referência:** Michalowski e Martel (2011), já usada na `D053`. Traz um exemplo resolvido e ábacos de 45° a 90°, com `kh` de 0,1 a 0,3 e B de 1 a 5·H.

### D056 — Largura máxima da ruptura na busca
* **Data:** 2027-01-02
* **Motivo:** em uma escavação confinada, a ruptura não pode ser mais larga que o trecho livre. Em um talude longo, ela pode ser mais larga que a esfera crítica.
* **Como:** campo opcional `max_width` na busca automática. A superfície é um elipsoide com `rx = rz`, e `ry` é ajustado em cada uma para que a cunha tenha a largura informada. Como nada varia em y no talude reto, a largura é proporcional a `ry`, e o ajuste é direto.
* **Largura da cunha:** a maior distância em y entre as bordas da superfície no terreno, ou no fundo da trinca. A resposta da busca traz esse valor em `width`, mesmo sem `max_width`.
* **Por que a largura é fixada no máximo:** com solo e talude uniformes em y, a ruptura mais larga é a crítica. Só uma sobrecarga de comprimento finito muda isso; nesse caso, a busca testa também larguras menores (B, 0,71·B, 0,5·B e assim por diante) e leva cerca de quatro vezes mais tempo.
* **Substitui `ry/rx`:** com `max_width`, a proporção informada não é usada. A opção não combina com o teste de proporções nem com `rz ≠ rx`.
* **Combina com:** Bishop e Spencer, `kh` crítico, camadas, água, sismo (também oblíquo), sobrecarga, limite inferior, trinca e face por pontos.
* **Combinação recusada:** canto ou arco em planta, em que a largura não é proporcional a `ry`.
* **Exemplo resolvido** (45°, 15 m, `kh = 0,2`, B = 2·H): `1.425`, contra `1.42`. Sem limite, `1.386`, com 2,86·H de largura. Com 1, 3 e 5·H, `1.662`, `1.364` e `1.325`.
* **Ábacos:** `F/tan φ` com `kh = 0,2`, `φ = 20°` e `c/(γ·H·tan φ) = 0,4`. Os valores publicados foram lidos nas figuras, com precisão de cerca de 0,05:

| Ângulo | | B = 1·H | 1,5·H | 2·H | 3·H | 5·H |
|---|---|---|---|---|---|---|
| 45° | GeoLEM3D | 4,51 | 4,05 | 3,87 | 3,70 | 3,60 |
| | Publicado | 4,60 | 4,05 | 3,85 | 3,60 | 3,45 |
| 60° | GeoLEM3D | 3,74 | 3,46 | 3,32 | 3,20 | 3,13 |
| | Publicado | 3,93 | 3,47 | 3,25 | 3,05 | 2,92 |
| 75° | GeoLEM3D | 3,05 | 2,84 | 2,75 | 2,69 | 2,64 |
| | Publicado | 3,42 | 2,95 | 2,80 | 2,60 | 2,48 |

* **Leitura da tabela:** a diferença é de até 5% entre 1,5 e 3·H, chega a −11% com 1·H a 75° e a +7% com 5·H. O artigo usa outra forma de ruptura, com um trecho plano no meio; em rupturas largas, ela dá FS menor que o elipsoide, e **o valor do programa pode ficar contra a segurança**. Fora de 1 a 5·H, há um aviso.
* **Otimização à parte**, com código próprio e malha de 300 × 300, em 24 casos de 45° a 75° com largura limitada: o valor da busca ficou de 0,7% abaixo a 1,3% acima do mínimo. Com a malha fina, as superfícies encontradas ficaram a até 0,7% dele; a diferença restante vem do limite de 80 divisões (`D053`).
* **Sem `max_width`:** nos 22 exemplos do seletor, 22 buscas do FS, 20 do `kh` crítico (em duas não há valor, antes e agora) e 22 análises idênticas às da tag `etapa-19`, com valores por coluna.
* **Tempo:** sem carga de comprimento finito, próximo ao da busca comum; até o dobro com camada fraca sobre rocha e Spencer.

### D057 — Largura máxima no site, no arquivo e no relatório
* **Data:** 2027-01-02
* **Complementa:** D056.
* **Painel:** campo **Largura máxima da ruptura**, em **Busca da Superfície Crítica**, em branco por padrão. Com ele preenchido, a busca usa o elipsoide com `rx = rz`, qualquer que seja a superfície na tela, e o teste de proporções some. Com canto ou arco em planta, o campo não aparece.
* **Resultados:** a tabela da busca e o relatório trazem a largura de cada cunha, com ou sem limite.
* **Notas:** na busca com esfera, o site lembra que uma ruptura mais larga pode ter FS menor. Com largura acima de 3·H, avisa que o FS ficou até 7% maior que o publicado, contra a segurança.
* **Sem comparação automática (escolha do usuário):** o FS sem limite não é calculado ao lado, para não dobrar o tempo.
* **Arquivo:** formato `13`, em que os limites da busca podem ter `max_width`. Os formatos `1` a `12` continuam abrindo. A versão 0.22.0 recusa o formato `13`.
* **Exemplos:** um roteiro pode trazer opções de busca (`busca`, em `roteiros.json`), que o seletor preenche. Só o 25 usa.
* **Testes:** `tests/fixtures/analises-0.22.0.json` guarda 14 análises geradas pelo código da tag `etapa-19`.

### D058 — Escopo da Etapa 21 e referências da ruptura larga
* **Data:** 2027-01-02
* **Escopo (escolha do usuário):** trecho central plano na ruptura larga. As opções não escolhidas estão em **Etapas futuras**, no `PIPELINE.md`.
* **Motivo:** em rupturas de 3 a 5·H, o elipsoide alongado dá FS até 7% acima do publicado, contra a segurança (`D056`).
* **Referências:** Michalowski e Martel (2011), com os valores já lidos nos ábacos para a `D056`; Michalowski e Drescher (2009, *Géotechnique*, 59(10), 839–850), que separa as duas metades da superfície 3D por um trecho plano. Este foi consultado por extração de texto, e não pelas figuras.
* **Referência descartada:** LEAME (Huang, 2014), exemplo 3D 1, que usa um cilindro com pontas elipsoidais. O FS 2D foi reproduzido, e o 3D, não (ver **Etapas futuras**).

### D059 — Trecho central de seção constante na superfície
* **Data:** 2027-01-02
* **Complementa:** D056.
* **Como:** o elipsoide é aberto ao meio em `y0`, e um trecho com a mesma seção, de comprimento `center_length`, separa as duas metades. Com comprimento zero, nada muda.
* **Busca com largura máxima:** as pontas crescem até `ry = R`; daí em diante, o trecho central completa a largura. Em geral, ele aparece a partir de cerca de 2·H.
* **Por que `ry` vai até `R` (escolha de método, e não regra publicada):** o comprimento das pontas não pode ser otimizado livremente. Com pontas curtas, a parede lateral fica quase vertical, e o método de Bishop, que obtém a normal pelo equilíbrio vertical, deixa de contar a resistência dela: o FS tende ao do caso 2D, sem sentido físico. Entre os limites testados no cálculo à parte, `R` foi o que mais se aproximou dos ábacos; com `0,5·R`, o FS cai mais 1% a 4%.
* **Malha:** 3/4 das divisões em y ficam nas pontas, porque no trecho central nada varia em y, salvo a carga, que entra pela parte coberta da coluna. As colunas são divididas nas linhas de saída da cunha, como na `D037`. Sem isso, todas as linhas do trecho central repetiam o mesmo erro, e o FS oscilava até 3% com a malha.
* **Combina com:** Bishop, Spencer, `kh` crítico, camadas, água, três estágios, sismo frontal, `kv`, sobrecarga, limite inferior, trinca e face por pontos.
* **Combinações recusadas:** canto ou arco em planta; sismo oblíquo ou direção calculada. Nestes dois últimos, a busca mantém o elipsoide alongado e avisa.
* **API:** `center_length` na superfície elipsoidal e em cada superfície da busca; `flat_center` (padrão: verdadeiro) nas opções da busca, que permite voltar ao elipsoide, para comparação.
* **Site 0.23.1:** pede `flat_center = false` até a 21.4, porque ainda não desenha nem aplica o trecho central.

### D060 — Validação do trecho central
* **Data:** 2027-01-02
* **Ábacos de Michalowski e Martel (2011):** `F/tan φ` com `kh = 0,2`, `φ = 20°` e `c/(γ·H·tan φ) = 0,4`, lidos nas figuras com precisão de cerca de 0,05:

| Ângulo | | B = 2·H | 3·H | 5·H |
|---|---|---|---|---|
| 45° | Elipsoide (`D056`) | 3,87 | 3,70 | 3,60 |
| | Com trecho central | 3,87 | 3,62 | 3,44 |
| | Publicado | 3,85 | 3,60 | 3,45 |
| 60° | Elipsoide (`D056`) | 3,32 | 3,20 | 3,13 |
| | Com trecho central | 3,25 | 3,09 | 2,95 |
| | Publicado | 3,25 | 3,05 | 2,92 |
| 75° | Elipsoide (`D056`) | 2,75 | 2,69 | 2,64 |
| | Com trecho central | 2,70 | 2,56 | 2,47 |
| | Publicado | 2,80 | 2,60 | 2,48 |

* **Rupturas estreitas:** até 1,5·H, nada muda. Com 1·H, o FS continua até 10% abaixo do publicado, a favor da segurança.
* **Malha:** entre a da busca (80 divisões em x) e a de 400 × 400, a diferença nesses casos é de até 0,3%.
* **Michalowski e Drescher (2009):** talude vertical, `φ = 0` e 10·H, `γH/c` de 4,018: FS de 1, com diferença de até 2%.
* **Soma com o caso 2D:** as colunas das pontas, juntas com as de um caso 2D com o comprimento do trecho, dão o mesmo FS em 7 combinações, por Bishop e Spencer, com diferença de até 0,3%.
* **Otimização à parte**, com código próprio, em 8 casos de 30° a 75° e 2 a 10·H: diferença de até 1,2%.
* **Efeito:** no talude do Exemplo 1, de 1,435 para 1,395 com 3·H e de 1,415 para 1,355 com 5·H.
* **Carga de comprimento finito:** com carga leve e curta, a ruptura mais larga pode passar a ser a crítica. Em um talude de 6 m com 100 kPa em 2 m, de 1,752 (15 m de largura) para 1,724 (30 m). Com carga pesada, a crítica continua estreita.
* **Lacuna:** não foi encontrado caso 3D publicado de equilíbrio limite com essa forma e superfície informada.

### D061 — Tabela da busca no painel
* **Data:** 2027-01-02
* **Erro corrigido (apontado pelo usuário):** com elipsoide, a coluna **Largura** (`D057`) deixou o botão **Aplicar** cortado.
* **Como:** o botão fica sob o FS de cada linha, e o centro e os semieixos passam a ser empilhados. A tabela cabe no painel também com Spencer e com direção de deslizamento.

### D062 — Trecho central no site, no arquivo e no relatório
* **Data:** 2027-01-02
* **Complementa:** D059. **Substitui:** a nota da D057 sobre FS até 7% maior acima de 3·H.
* **Painel:** campo **Trecho central em y**, na superfície elipsoidal; some com canto ou arco em planta. Um aviso lembra que pontas curtas, com `ry` bem menor que `rx`, podem dar FS baixo demais.
* **Busca com largura máxima:** passa a usar sempre a nova forma, sem opção de voltar ao elipsoide alongado (escolha do usuário, ao confirmar o plano). O FS de rupturas largas diminui em relação à versão 0.23.1.
* **Resultados:** a tabela da busca mostra o comprimento do trecho (`Lc`), e uma nota explica a forma. O relatório traz uma coluna a mais.
* **Aba Didático:** a equação do braço ganha a regra do trecho central, e cada coluna indica se está nele ou na ponta.
* **Cena 3D:** a superfície aparece com as duas pontas afastadas, ligadas pelo trecho reto. A parede da trinca acompanha a mesma forma.
* **Arquivo:** formato `14`, com `center_length` opcional na superfície. Os formatos `1` a `13` continuam abrindo. A versão 0.23.1 recusa o formato `14`.
* **Exemplos:** no 25, mudam as buscas com 45 m (de 1,364 para 1,333) e 75 m (de 1,325 para 1,267) e a com 30 m sem sismo (de 1,853 para 1,833; o artigo cita 1,82). O 26 é o ábaco de 60° com 5·H: FS de 1,074, contra cerca de 1,06.
* **Testes:** `tests/fixtures/analises-0.23.0.json` guarda 14 análises calculadas com o código da tag `etapa-20`.
