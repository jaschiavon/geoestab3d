# EXEMPLOS_ACADEMICOS.md — GEOEstab3D

Guia didático e roteiro de exemplos acadêmicos reproduzíveis para o **GEOEstab3D** (Método de Bishop 3D Simplificado, critério de Mohr-Coulomb).

> **Observação:** Todos os valores de referência abaixo foram validados na suíte automatizada (`pytest`) no Google Colab com backend Python (`v0.3.1`). Ao utilizar a versão web publicada, confirme que o selo no topo exibe **`● API FastAPI conectada`** (verde) antes de comparar os resultados.

---

## Exemplo 1 — Talude homogêneo seco (Superfície esférica — Benchmark)

**Objetivo didático:** Compreender a discretização em colunas 3D, a convenção geométrica do talude e a convergência iterativa do Fator de Segurança ($FS$).

### Parâmetros de entrada
* **Geometria do talude:** talude simples analítico padrão do sistema (`H = 10 m`, inclinação padrão).
* **Solo (homogêneo):** parâmetros padrão do caso seco.
* **Poropressão:** `none` (condição drenada/seca).
* **Superfície de ruptura:** Esférica (`sphere`).
* **Malha:** `50 × 50`.

### Resultado esperado (Gabarito)
* **`FS` (Bishop 3D):** **`1.644087`**
* **Iterações até convergência:** `6`
* **Colunas ativas:** `972`
* **Volume da cunha:** `1380.91 m³`
* **Status:** `converged`

### Atividade sugerida em sala
1. Execute o caso com malha `24 × 24` e depois com `50 × 50`. Compare o número de colunas ativas e a variação de `FS`.
2. Ative a visualização **Colunas** e **Vetores** na cena 3D. Identifique onde ocorrem os maiores pesos ($W$) e os menores valores de $m_lpha$.

---

## Exemplo 2 — Efeito da poropressão uniforme ($r_u = 0.20$)

**Objetivo didático:** Avaliar a redução de tensão efetiva normal ($\sigma' = \sigma - u$) e seu impacto direto na resistência ao cisalhamento ao longo da base das colunas.

### Parâmetros de entrada
* **Mesma geometria e superfície do Exemplo 1.**
* **Poropressão:** `ru` com coeficiente `ru = 0.20`.
* **Malha:** `50 × 50`.

### Resultado esperado (Gabarito)
* **`FS` (Bishop 3D):** **`1.380155`**
* **Iterações:** `6`
* **Redução relativa vs. caso seco:** aproximadamente **`-16.1%`** ($\Delta FS = -0.263932$).

### Verificação de consistência
* Ao ajustar `ru = 0.00`, o resultado deve ser **exatamente idêntico** ao Exemplo 1 (`diff = 0.00e+00`).

---

## Exemplo 3 — Nível d'água horizontal (`z = 6.0 m`)

**Objetivo didático:** Diferenciar a parametrização por razão de poropressão ($r_u$) da poropressão hidrostática definida por elevação piezométrica ($u = \gamma_w \cdot h_w$).

### Parâmetros de entrada
* **Mesma geometria e superfície do Exemplo 1.**
* **Poropressão:** `piezometric` com nível d'água horizontal `z = 6.0 m`.
* **Malha:** `50 × 50`.

### Resultado esperado (Gabarito)
* **`FS` (Bishop 3D):** **`0.953839`** (condição crítica / ruptura iminente: `FS < 1.0`)
* **Iterações:** `6`

### Pergunta para discussão
Por que o caso com nível d'água em `z = 6.0 m` apresenta `FS < 1.0`, enquanto o caso com `ru = 0.20` permanece estável (`FS = 1.38`)?

---

## Exemplo 4 — Talude estratificado em 2 camadas (Base de argila mole)

**Objetivo didático:** Analisar a influência de um estrato inferior de baixa resistência sobre o fator de segurança global em um modelo tridimensional.

### Parâmetros de entrada
* **Solo:** 2 camadas horizontais (camada superior mais resistente e camada inferior de argila mole).
* **Poropressão:** `none`.
* **Malha:** `50 × 50`.

### Resultado esperado (Gabarito)
* **`FS` (Bishop 3D):** **`0.990223`**
* **Iterações:** `4`

### Verificação de consistência
* Se ambas as camadas receberem exatamente os mesmos parâmetros geotécnicos do solo homogêneo, o sistema deve reproduzir o Exemplo 1 (`diff = 0.00e+00`).

---

## Exemplo 5 — Busca automática da superfície crítica (Grid Search)

**Objetivo didático:** Ilustrar como a posição do centro $(x_0, z_0)$ e o raio $R$ governam o mínimo global de estabilidade.

### Parâmetros de entrada
* **Modo:** `/search` (Grid Search).
* **Malha por superfície:** `20 × 20`.
* **Espaço de busca padrão:** `27` superfícies candidatas.

### Resultado esperado (Gabarito)
* **`FS_crit`:** **`1.541109`**
* **Superfície crítica:** `x0 = 0.0`, `z0 = 16.0`, `R = 15.0`
* **Candidatas válidas:** `27 / 27`

### Atividade sugerida em sala
1. Clique em **Buscar Crítica (/search)**.
2. No ranking exibido em **Resultados**, clique em **Aplicar** na primeira candidata para atualizar a cena 3D.
3. Compare visualmente a posição da superfície crítica com a superfície inicial do Exemplo 1.

---

## Exemplo 6 — Reconstrução didática passo a passo do $FS$

**Objetivo didático:** Conectar a teoria do método de Bishop 3D Simplificado à implementação numérica.

### Procedimento
1. Execute o Exemplo 1 (`50 × 50`).
2. Abra a aba **Didático**.
3. Clique em uma coluna **central** na cena 3D (evite colunas muito próximas da borda, onde a altura $h pprox 0$).
4. Verifique os valores exibidos para:
   * Peso da coluna ($W$) e força de poropressão ($u \cdot A_{	ext{planta}}$)
   * Fator geométrico $m_lpha$
   * Parcela resistente da coluna no numerador de Bishop 3D
   * Somatórios globais do numerador e do denominador

### Gabarito de consistência numérica
* No backend, a reconstrução do `FS` a partir do payload didático resulta em **`rebuilt_fs = 1.644087`**, com diferença numérica de apenas **`2.44e-15`** (precisão de ponto flutuante IEEE 754).

---

## Comparação adicional — Superfície elipsoidal anisotrópica

| Caso (malha 50×50) | FS | Volume | Observação |
| :--- | :---: | :---: | :--- |
| Esfera padrão | `1.644087` | `1380.91 m³` | Referência |
| Elipsoide isotrópico (`rx = ry = rz`) | `1.644087` | `1380.91 m³` | `diff = 0.00e+00` |
| Esfera com refino de borda | `1.637535` | `1382.45 m³` | `1176` colunas |
| Elipsoide anisotrópico (`ry = 10`) | `1.775291` | `920.61 m³` | Efeito 3D de estreitamento |
