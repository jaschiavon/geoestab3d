# EXEMPLOS_ACADEMICOS.md — GeoLEM3D

Oito roteiros de aula para o **GeoLEM3D** (método de Bishop 3D Simplificado, critério de Mohr-Coulomb), com todos os dados de entrada e o resultado esperado.

## Como usar
1. Abra `https://jaschiavon.github.io/geolem3d/` e aguarde o selo verde **`● Cálculo no navegador`**.
2. Em **Exemplos → Carregar exemplo**, escolha o roteiro. O site preenche as entradas, calcula e mostra o FS esperado.
3. Se alterar alguma entrada, o seletor passa a **Dados próprios**. Carregue o exemplo de novo para voltar ao ponto de partida.

Em telas com menos de 1100 px, use os botões **Dados** e **Resultados**, no topo, para abrir e fechar os painéis. Recomenda-se uma tela de pelo menos 768 px; no celular, o painel aberto cobre a cena 3D.

**Convenções:** o talude sobe no sentido +x; o pé fica em `x pé` e a cota do patamar inferior é `z base`. As coordenadas do centro seguem a ordem (x0; y0; z0).

> As entradas e os resultados vêm de `frontend/src/examples/roteiros.json`. O teste `tests/test_roteiros.py` confere esse arquivo com o núcleo e com este documento.

---

## Exemplo 1 — Talude homogêneo seco

**Objetivo:** entender a divisão em colunas 3D, a geometria do talude e a convergência iterativa do fator de segurança (FS).

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 10 m; β = 45°; x pé = 0 m; z base = 0 m |
| Solo | c' = 15 kPa; φ' = 25°; γ = 18 kN/m³ |
| Poropressão | Seco |
| Superfície | Esfera: centro (2; 0; 14) m; R = 15 m |
| Malha | 50 × 50, sem refino de borda |

### Resultado esperado
**FS = 1.6441** (6 iterações; 972 colunas ativas; volume 1380.9 m³)

### Atividade
1. Mude a malha para `24 × 24` e clique em **Analisar**. O resultado deve ser FS = 1.6530, com 226 colunas.
2. Compare os dois valores de FS. A diferença justifica usar a malha mais fina?
3. Na cena 3D, ative **Colunas** e **Vetores**. Onde estão as colunas mais pesadas? E as de menor `m_α` (cores mais próximas do vermelho)?

---

## Exemplo 2 — Poropressão uniforme (ru = 0,20)

**Objetivo:** avaliar como a poropressão reduz a tensão efetiva e, com ela, a resistência na base das colunas.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 10 m; β = 45°; x pé = 0 m; z base = 0 m |
| Solo | c' = 15 kPa; φ' = 25°; γ = 18 kN/m³ |
| Poropressão | Coeficiente ru = 0.2 |
| Superfície | Esfera: centro (2; 0; 14) m; R = 15 m |
| Malha | 50 × 50, sem refino de borda |

### Resultado esperado
**FS = 1.3802** (6 iterações; 972 colunas ativas; volume 1380.9 m³)

A redução em relação ao Exemplo 1 é de cerca de 16%.

### Atividade
1. Calcule o FS para `ru` = 0, 0.1, 0.2 e 0.3. Os valores esperados são 1.6441, 1.5119, 1.3802 e 1.2490.
2. Faça o gráfico de FS em função de `ru`. A relação é aproximadamente linear? Por quê?
3. Com `ru = 0`, o resultado é igual ao do Exemplo 1? Explique.

---

## Exemplo 3 — Nível d'água horizontal (z = 6 m)

**Objetivo:** ver os dois efeitos da água parada: a poropressão reduz a resistência, e a água acima do terreno apoia o talude.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 10 m; β = 45°; x pé = 0 m; z base = 0 m |
| Solo | c' = 15 kPa; φ' = 25°; γ = 18 kN/m³ |
| Poropressão | Nível d'água z = 6 m; γw = 9.81 kN/m³ |
| Superfície | Esfera: centro (2; 0; 14) m; R = 15 m |
| Malha | 50 × 50, sem refino de borda |

### Resultado esperado
**FS = 1.7282** (7 iterações; 972 colunas ativas; volume 1380.9 m³)

O nível d'água fica 6 m acima do pé, como em um talude à beira de um reservatório. O programa considera:
* **Poropressão na base:** `u = γw · (z_água − z_base da coluna)`.
* **Água acima do terreno:** o peso `Pw` sobre a coluna e o empuxo horizontal `Hw` contra a face do talude.

O FS é maior que o do caso seco (Exemplo 1) porque o apoio da água supera a perda de resistência.

### Atividade
1. Calcule o FS para `z` = 0, 2, 4 e 6 m. Os valores esperados são 1.6217, 1.5874, 1.6097 e 1.7282.
2. Faça o gráfico de FS em função de `z`. Por que o FS primeiro diminui e depois aumenta?
3. Na aba **Didático**, clique em uma coluna próxima ao pé e veja `Pw` e `Hw`. Que efeito cada um tem sobre a parcela solicitante?
4. Se o reservatório baixar depressa, a água externa some, mas parte da poropressão permanece. Mantendo a poropressão e limitando a água ao terreno, o núcleo calcula FS = 1.222. Por que o rebaixamento rápido é perigoso? (Esse caso usa um perfil de nível d'água, ainda não disponível no site.)

---

## Exemplo 4 — Duas camadas, base de argila mole

**Objetivo:** analisar a influência de uma camada inferior de baixa resistência no FS.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 10 m; β = 45°; x pé = 0 m; z base = 0 m |
| Camada: Areia compacta | z_top = 10 m; c' = 15 kPa; φ' = 25°; γ = 18 kN/m³ |
| Camada: Argila mole | z_top = 4 m; c' = 5 kPa; φ' = 15°; γ = 17 kN/m³ |
| Poropressão | Seco |
| Superfície | Esfera: centro (2; 0; 14) m; R = 15 m |
| Malha | 50 × 50, sem refino de borda |

### Resultado esperado
**FS = 0.9902** (4 iterações; 972 colunas ativas; volume 1380.9 m³)

A opção **Multicamadas** precisa estar marcada; o seletor de exemplos já faz isso.

### Atividade
1. Iguale os parâmetros da camada inferior aos da superior. O FS deve voltar ao do Exemplo 1.
2. Volte ao exemplo e mude o topo da argila mole de 4 m para 2 m. O que acontece com o FS?
3. Na aba **Didático**, clique em colunas diferentes e veja a **Camada na base**. Que parte da superfície passa pela argila mole?

---

## Exemplo 5 — Busca da superfície crítica

**Objetivo:** ver como a posição do centro e o raio controlam o menor FS.

### Entradas
As mesmas do Exemplo 1. O botão **Buscar superfície crítica** faz a busca em três fases:

1. **Varredura:** testa centros (x0; z0) e cotas do ponto mais baixo da esfera, em uma faixa proporcional ao talude.
2. **Refino:** a partir das melhores regiões, desloca a superfície em passos cada vez menores. O refino pode sair da faixa inicial.
3. **Conferência:** recalcula cada mínimo encontrado com malha mais fina.

O raio é a distância vertical entre o centro e o ponto mais baixo: `R = z0 − cota mais baixa`.

### Resultado esperado
**FS = 1.4896** para x0 = -0.883 m, z0 = 15.657 m e R = 15.657 m. O ponto mais baixo da esfera fica na cota do pé.

### Atividade
1. Carregue o Exemplo 1, clique em **Buscar superfície crítica** e depois em **Aplicar**. O site usa a malha da busca, e o FS da análise é igual ao da tabela.
2. Compare com o FS do Exemplo 1 (1.6441). O que mudou na posição da superfície?
3. Mude a altura para 20 m e busque de novo. O resultado deve ser FS = 1.0925. Depois mude `c'` para 30 kPa: o FS volta a 1.4896. Que grandeza adimensional explica isso?
4. Volte ao Exemplo 1 e, em **Limites da busca**, preencha `x0 mín.` com 2 m. O resultado deve ser FS = 1.5678, com um aviso. O que o aviso indica?

### Comparação com a literatura
Problema 1(a) da ACADS (Giam e Donald, 1989): H = 10 m, talude 2H:1V, `c' = 3 kPa`, `φ' = 19,6°` e `γ = 20 kN/m³`.

| Análise (Bishop, superfície crítica) | Referência | GeoLEM3D |
| :--- | :---: | :---: |
| 2D, circular | 0.987 (Slide 7.0); valor de referência: 1.00 | 0.985 |
| 3D, esférica | 1.045 (Slide3) | 1.042 |

* Os valores do Slide e do Slide3 vêm do manual de verificação da Rocscience (*Slope Stability Verification 2D Extruded*, problema 1).
* O valor 2D vem do núcleo, com superfície cilíndrica; essa opção não existe no site.

---

## Exemplo 6 — Cálculo manual do FS

**Objetivo:** ligar as equações de Bishop 3D Simplificado aos números do programa.

### Entradas
As mesmas do Exemplo 1.

### Equações
* Parcela resistente: `R = [c' · A_p + (W + Pw − u · A_p) · tan φ'] / m_α`
* Fator geométrico: `m_α = cos θ + (sen α_x · tan φ') / FS`
* Parcela solicitante: `D = (W + Pw) · sen α_x − Hw`
* Fator de segurança: `FS = Σ R / Σ D`
* `Pw` e `Hw` representam a água acima do terreno e são zero neste exemplo.

### Atividade
1. Carregue o Exemplo 1 e abra a aba **Didático**.
2. Clique em uma coluna central na cena 3D e anote `W`, `u`, `A_p`, `α_x` e `cos θ`.
3. Calcule `m_α`, `R` e `D` e compare com os valores do painel.
4. Confira `FS = Σ R / Σ D` no quadro **Somatórios**.

### Resultado esperado
* Somatórios: `Σ R = 18979.23 kN`, `Σ D = 11543.93 kN` e FS = 1.6441.
* Exemplo resolvido, coluna em (4.70; 0.30) m, com `W = 35.33 kN`, `u = 0`, `A_p = 0.36 m²`, `sen α_x = 0.1800` e `cos θ = 0.9835`:
  * `m_α = 0.9835 + (0.1800 × tan 25°) / 1.6441 = 1.0345`
  * `R = (15 × 0.36 + 35.33 × tan 25°) / 1.0345 = 21.14 kN`
  * `D = 35.33 × 0.1800 = 6.36 kN`

---

## Exemplo 7 — Elipsoide estreito (ry = 10 m)

**Objetivo:** ver o efeito 3D quando a superfície fica mais estreita na direção transversal.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 10 m; β = 45°; x pé = 0 m; z base = 0 m |
| Solo | c' = 15 kPa; φ' = 25°; γ = 18 kN/m³ |
| Poropressão | Seco |
| Superfície | Elipsoide: centro (2; 0; 14) m; rx = 15 m; ry = 10 m; rz = 15 m |
| Malha | 50 × 50, sem refino de borda |

### Resultado esperado
**FS = 1.7753** (7 iterações; 972 colunas ativas; volume 920.6 m³)

### Atividade
1. Mude `ry` para 15 m. O FS deve ser igual ao do Exemplo 1. Por quê?
2. Compare o volume e o FS com `ry` = 10 e 15 m. Por que a superfície estreita resulta em FS maior?
3. Aumente `ry` para 30 e depois 60 m. O FS diminui e tende a um limite. Que análise ele representa?

---

## Exemplo 8 — Caso publicado: elipsoide de Zhang (1988)

**Objetivo:** comparar o programa com um resultado 3D da literatura.

O caso parte do talude 2H:1V de Fredlund e Krahn (1977), com círculo de raio 80 ft. Zhang (1988) o estendeu para 3D com um elipsoide de semieixo transversal de 66,9 m. As coordenadas foram convertidas para a origem no pé do talude.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 12.2 m; β = 26.565°; x pé = 0 m; z base = 0 m |
| Solo | c' = 28.7 kPa; φ' = 20°; γ = 18.85 kN/m³ |
| Poropressão | Seco |
| Superfície | Elipsoide: centro (6.1; 0; 21.3) m; rx = 24.4 m; ry = 66.9 m; rz = 24.4 m |
| Malha | 50 × 50, sem refino de borda |

### Resultado esperado
**FS = 2.1740** (5 iterações; 1004 colunas ativas; volume 12098.4 m³)

### Comparação

| Análise | Referência | GeoLEM3D | Diferença |
| :--- | :---: | :---: | :---: |
| 2D, Bishop (Fredlund e Krahn, 1977) | 2.080 | 2.081 | menor que 0,1% |
| 3D, equilíbrio limite (Zhang, 1988) | 2.122 | 2.174 | +2,4% |
| 3D, elementos finitos (Griffiths e Marquez, 2007) | 2.17 | 2.174 | +0,2% |

* O valor 2D vem do núcleo, com superfície cilíndrica; essa opção não existe no site.
* O método de Zhang não é o de Bishop, portanto alguma diferença é esperada.
* A resistência e o peso específico variam um pouco entre as publicações, por causa da conversão de unidades (`c'` de 28,7 a 29,3 kPa e `γ` de 18,8 a 19,2 kN/m³).

### Atividade
1. Calcule com malhas `24 × 24`, `50 × 50` e `80 × 80`. O FS estabiliza?
2. Compare os valores 2D e 3D. Por que o FS 3D é maior? Por que aqui a diferença é menor que a do Exemplo 7?

### Referências
* Fredlund, D. G.; Krahn, J. (1977). Comparison of slope stability methods of analysis. *Canadian Geotechnical Journal*, 14(3), 429–439.
* Zhang, X. (1988). Three-dimensional stability analysis of concave slopes in plan view. *Journal of Geotechnical Engineering*, 114(6), 658–671.
* Griffiths, D. V.; Marquez, R. M. (2007). Three-dimensional slope stability analysis by elasto-plastic finite elements. *Géotechnique*, 57(6), 537–546.
* Os resultados de Zhang e de Griffiths e Marquez foram consultados em publicações que os citam ou em trechos dos artigos; confira os originais antes de citá-los.
