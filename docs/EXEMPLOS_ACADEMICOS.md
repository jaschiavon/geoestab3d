# EXEMPLOS_ACADEMICOS.md — GeoLEM3D

Vinte e seis roteiros de aula para o **GeoLEM3D** (métodos de Bishop 3D Simplificado e de Spencer 3D, critério de Mohr-Coulomb), com todos os dados de entrada e o resultado esperado.

## Como usar
1. Abra `https://jaschiavon.github.io/geolem3d/` e aguarde o selo verde **`● Cálculo no navegador`**.
2. Em **Exemplos → Carregar exemplo**, escolha o roteiro. O site preenche as entradas, calcula e mostra o FS esperado.
3. Se alterar alguma entrada, o seletor passa a **Dados próprios**. Carregue o exemplo de novo para voltar ao ponto de partida.
4. Em **Arquivo e relatório**, use **Salvar análise** para guardar as entradas em um arquivo JSON, **Abrir análise** para retomá-las e **Gerar relatório** para imprimir ou salvar em PDF. Título, autor e observações são opcionais.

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
**FS = 1.6249** (6 iterações; 972 colunas ativas; volume 1380.9 m³)

### Atividade
1. Mude a malha para `24 × 24` e clique em **Analisar**. O resultado deve ser FS = 1.6315, com 226 colunas.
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
**FS = 1.3622** (6 iterações; 972 colunas ativas; volume 1380.9 m³)

A redução em relação ao Exemplo 1 é de cerca de 16%.

### Atividade
1. Calcule o FS para `ru` = 0, 0.1, 0.2 e 0.3. Os valores esperados são 1.6249, 1.4933, 1.3622 e 1.2317.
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
**FS = 1.7033** (7 iterações; 972 colunas ativas; volume 1380.9 m³)

O nível d'água fica 6 m acima do pé, como em um talude à beira de um reservatório. O programa considera:
* **Poropressão na base:** `u = γw · (z_água − z_base da coluna)`.
* **Água acima do terreno:** o peso `Pw` sobre a coluna e o empuxo horizontal `Hw` contra a face do talude.

O FS é maior que o do caso seco (Exemplo 1) porque o apoio da água supera a perda de resistência.

### Atividade
1. Calcule o FS para `z` = 0, 2, 4 e 6 m. Os valores esperados são 1.6011, 1.5651, 1.5870 e 1.7033.
2. Faça o gráfico de FS em função de `z`. Por que o FS primeiro diminui e depois aumenta?
3. Na aba **Didático**, clique em uma coluna próxima ao pé e veja `Pw` e `Hw`. Que efeito cada um tem sobre a parcela solicitante?
4. Se o reservatório baixar depressa, a água externa some, mas parte da poropressão permanece. Mantendo a poropressão e limitando a água ao terreno, o núcleo calcula FS = 1.200. Por que o rebaixamento rápido é perigoso? (O Exemplo 9 trata desse caso.)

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
**FS = 0.9653** (5 iterações; 972 colunas ativas; volume 1380.9 m³)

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
2. **Refino:** a partir das melhores regiões, desloca a superfície em passos cada vez menores. O refino pode sair da faixa inicial. Se uma dessas superfícies aflorar perto do pé, testa também as que vão do pé à crista, com vários recuos e curvaturas.
3. **Conferência:** recalcula cada mínimo encontrado com malha mais fina.

O raio é a distância vertical entre o centro e o ponto mais baixo: `R = z0 − cota mais baixa`.

### Resultado esperado
**FS = 1.4693** para x0 = -1.219 m, z0 = 15.909 m e R = 15.956 m. A superfície aflora no pé, e o ponto mais baixo da esfera fica 5 cm abaixo da cota dele.

### Atividade
1. Carregue o Exemplo 1, clique em **Buscar superfície crítica** e depois em **Aplicar**. O site usa a malha da busca, e o FS da análise é igual ao da tabela.
2. Compare com o FS do Exemplo 1 (1.6249). O que mudou na posição da superfície?
3. Mude a altura para 20 m e busque de novo. O resultado deve ser FS = 1.0746. Depois mude `c'` para 30 kPa: o FS volta a praticamente o mesmo valor (1.4694). Que grandeza adimensional explica isso?
4. Volte ao Exemplo 1 e, em **Limites da busca**, preencha `x0 mín.` com 2 m. O resultado deve ser FS = 1.5488, com um aviso. O que o aviso indica?

### Comparação com a literatura
Problema 1(a) da ACADS (Giam e Donald, 1989): H = 10 m, talude 2H:1V, `c' = 3 kPa`, `φ' = 19,6°` e `γ = 20 kN/m³`.

| Análise (Bishop, superfície crítica) | Referência | GeoLEM3D |
| :--- | :---: | :---: |
| 2D, circular | 0.987 (Slide 7.0); valor de referência: 1.00 | 0.985 |
| 3D, esférica | 1.045 (Slide3) | 1.040 |

* Os valores do Slide e do Slide3 vêm do manual de verificação da Rocscience (*Slope Stability Verification 2D Extruded*, problema 1).
* O valor 2D vem do núcleo, com superfície cilíndrica; essa opção não existe no site.

---

## Exemplo 6 — Cálculo manual do FS

**Objetivo:** ligar as equações de Bishop 3D Simplificado aos números do programa.

### Entradas
As mesmas do Exemplo 1.

### Equações
* Parcela resistente: `R = [c' · A_p + (W + Pw + Q − u · A_p) · tan φ'] / m_α`
* Fator geométrico: `m_α = cos θ + (sen α_x · tan φ') / FS`
* Parcela solicitante: `D = (W + Pw + Q) · sen α_x − Hw + S`
* Braço de momento: `b`, raio da seção da esfera na posição `y` da coluna: `b = √(R² − y²)`
* Fator de segurança: `FS = Σ (R · b) / Σ (D · b)`
* `Pw` e `Hw` representam a água acima do terreno; `Q`, a sobrecarga (Exemplo 11); `S`, o sismo (Exemplo 10). Todos são zero neste exemplo.

### Atividade
1. Carregue o Exemplo 1 e abra a aba **Didático**.
2. Clique em uma coluna central na cena 3D e anote `W`, `u`, `A_p`, `α_x` e `cos θ`.
3. Calcule `m_α`, `R`, `D` e `b` e compare com os valores do painel.
4. Confira `FS = Σ (R · b) / Σ (D · b)` no quadro **Somatórios**.
5. O FS vem do equilíbrio de momentos em torno de um eixo horizontal. Por que as colunas longe do plano central têm braço menor? Em uma análise 2D, o braço faria diferença?

### Resultado esperado
* Somatórios: `Σ (R · b) = 261278 kN·m`, `Σ (D · b) = 160796 kN·m` e FS = 1.6249.
* Exemplo resolvido, coluna em (4.70; 0.30) m, com `W = 35.33 kN`, `u = 0`, `A_p = 0.36 m²`, `sen α_x = 0.1800` e `cos θ = 0.9835`:
  * `m_α = 0.9835 + (0.1800 × tan 25°) / 1.6249 = 1.0351`
  * `R = (15 × 0.36 + 35.33 × tan 25°) / 1.0351 = 21.13 kN`
  * `D = 35.33 × 0.1800 = 6.36 kN`
  * `b = √(15² − 0.30²) = 15.00 m`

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
**FS = 1.7418** (7 iterações; 972 colunas ativas; volume 920.6 m³)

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
**FS = 2.1557** (5 iterações; 1004 colunas ativas; volume 12098.4 m³)

### Comparação

| Análise | Referência | GeoLEM3D | Diferença |
| :--- | :---: | :---: | :---: |
| 2D, Bishop (Fredlund e Krahn, 1977) | 2.080 | 2.081 | menor que 0,1% |
| 3D, equilíbrio limite (Zhang, 1988) | 2.122 | 2.156 | +1,6% |
| 3D, elementos finitos (Griffiths e Marquez, 2007) | 2.17 | 2.156 | -0,7% |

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

---

## Exemplo 9 — Rebaixamento rápido (de z = 6 m para 0 m)

**Objetivo:** comparar o FS antes e depois do rebaixamento rápido do reservatório do Exemplo 3.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 10 m; β = 45°; x pé = 0 m; z base = 0 m |
| Solo | c' = 15 kPa; φ' = 25°; γ = 18 kN/m³ |
| Poropressão | Rebaixamento rápido: nível inicial = 6 m; nível final = 0 m; γw = 9.81 kN/m³ |
| Superfície | Esfera: centro (2; 0; 14) m; R = 15 m |
| Malha | 50 × 50, sem refino de borda |

### Resultado esperado
**FS = 1.1997** (6 iterações; 972 colunas ativas; volume 1380.9 m³)

Antes do rebaixamento, FS = 1.7033 (Exemplo 3). O site mostra os dois valores.

### Hipóteses
* **Sem dissipação:** o reservatório baixa antes de o solo drenar. No trecho exposto da face, o nível d'água passa a acompanhar o terreno: `u = γw · (z_terreno − z_base da coluna)`.
* **Água externa:** some acima do nível final. O apoio que ela dava à face desaparece.
* **Tensões efetivas:** a análise usa `c'` e `φ'`. Ela não substitui a análise não drenada em estágios (Duncan, Wright e Wong, 1990), usada em projeto de barragens de solo pouco permeável.
* **Nível inicial horizontal:** o solo abaixo dele está saturado, e a água, em equilíbrio com o reservatório.

### Comparação com os ábacos de Morgenstern (1963)
Talude 3H:1V, `c'/(γH) = 0.025`, `φ' = 30°`, `γ = 2γw`, totalmente submerso antes do rebaixamento de altura L. Valores 2D, do núcleo, para o círculo crítico tangente à cota indicada:

| L/H | Círculo tangente a | Ábaco | GeoLEM3D |
| :---: | :--- | :---: | :---: |
| 1,0 | base | 1.20 | 1.200 |
| 0,5 | base | 1.52 | 1.516 |
| 0,5 | H/4 acima da base | 1.41 (interpolado) | 1.434 |
| 0,5 | H/2 acima da base | 1.48 | 1.504 |

### Atividade
1. Mantenha o nível inicial em 6 m e calcule para nível final = 6, 4, 2 e 0 m. Os valores esperados são 1.7033, 1.4069, 1.2537 e 1.1997. Em que trecho o FS cai mais depressa?
2. Com nível final de 0 m, calcule para nível inicial = 2, 4, 6, 8 e 10 m. Os valores esperados são 1.5003, 1.3575, 1.1997, 1.0476 e 0.9166. Compare com o FS antes de cada rebaixamento.
3. Use **Buscar superfície crítica** com o rebaixamento e com o nível horizontal de 6 m. Os valores esperados são FS = 1.0994 e FS = 1.6077. A superfície crítica é a mesma?
4. Na aba **Didático**, compare `u`, `Pw` e `Hw` de uma coluna próxima ao pé com os do Exemplo 3. O que mudou?

### Referências
* Morgenstern, N. R. (1963). Stability charts for earth slopes during rapid drawdown. *Géotechnique*, 13(2), 121–131.
* Chart solutions for analysis of earth slopes (1971). *Highway Research Record*, 345. Os valores do ábaco vêm dos exemplos resolvidos desta publicação.
* Duncan, J. M.; Wright, S. G.; Wong, K. S. (1990). Slope stability during rapid drawdown. *H. Bolton Seed Memorial Symposium Proceedings*, v. 2, 253–272.

---

## Exemplo 10 — Sismo pseudoestático (kh = 0,10)

**Objetivo:** ver como uma força horizontal, proporcional ao peso, reduz o FS do talude do Exemplo 1.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 10 m; β = 45°; x pé = 0 m; z base = 0 m |
| Solo | c' = 15 kPa; φ' = 25°; γ = 18 kN/m³ |
| Poropressão | Seco |
| Sismo | kh = 0.1 |
| Superfície | Esfera: centro (2; 0; 14) m; R = 15 m |
| Malha | 50 × 50, sem refino de borda |

### Resultado esperado
**FS = 1.3892** (6 iterações; 972 colunas ativas; volume 1380.9 m³)

Sem sismo, FS = 1.6249 (Exemplo 1). O site mostra os dois valores.

### Hipóteses
* **Força sísmica:** `kh · W` em cada coluna, horizontal, no sentido do deslizamento e aplicada no centro de gravidade (`z_cg`).
* **Parcela do sismo:** `S = kh · W · (z0 − z_cg) / r`, em que `r` é a distância do eixo à base da coluna. Ela aumenta só a parcela solicitante, porque o método de Bishop obtém a força normal pelo equilíbrio vertical.
* **Simplificações:** sem componente vertical (veja o Exemplo 18), sem aumento de poropressão e sem perda de resistência. O método não serve para avaliar liquefação.
* **Com água:** a força usa o peso total do solo, e a pressão hidrodinâmica do reservatório não é considerada.

### Comparação com a literatura
Exemplo 1 de Loukidis, Bandini e Salgado (2003): H = 25 m, talude 3H:1V, `c' = 25 kPa`, `φ' = 30°` e `γ = 20 kN/m³`. Com o coeficiente sísmico crítico dos autores, o FS deve ficar perto de 1. Valores 2D, para o círculo crítico que passa pelo pé:

| Condição | kh | Bishop, Slide | Bishop, GeoLEM3D |
| :--- | :---: | :---: | :---: |
| Seco | 0.432 | 0.991 | 0.991 |
| ru = 0,5 | 0.132 | 0.987 | 0.986 |

* Os valores do Slide vêm do manual de verificação da Rocscience (*Slide Verification Manual*, Parte 2, problema 62).
* Os valores 2D do GeoLEM3D vêm do núcleo, com superfície cilíndrica; essa opção não existe no site.

### Atividade
1. Calcule o FS para `kh` = 0, 0.05, 0.1, 0.15 e 0.2. Os valores esperados são 1.6249, 1.4992, 1.3892, 1.2922 e 1.2061. A relação é linear?
2. Por tentativas, encontre o `kh` que resulta em FS = 1 nesta superfície (coeficiente sísmico crítico). O valor esperado é cerca de 0.348. Depois, marque **Calcular o kh crítico** e confira.
3. Use **Buscar superfície crítica** com `kh = 0.1`. O resultado deve ser FS = 1.2751. Compare com a busca do Exemplo 5 (1.4693): o raio aumentou ou diminuiu?
4. Acrescente o nível d'água horizontal do Exemplo 3 (z = 6 m). O FS deve ser 1.3844, quase igual ao do talude seco, embora sem sismo os valores sejam 1.7033 e 1.6249. Por que o sismo reduz mais o FS do talude com água?
5. Na aba **Didático**, escolha uma coluna e confira `S` com a equação acima.

### Referências
* Loukidis, D.; Bandini, P.; Salgado, R. (2003). Stability of seismically loaded slopes using limit analysis. *Géotechnique*, 53(5), 463–479. O artigo foi consultado por meio do manual do Slide; confira o original antes de citá-lo.

---

## Exemplo 11 — Sobrecarga na crista (20 kPa)

**Objetivo:** ver o efeito de uma carga uniforme na crista, da sua posição e da combinação com o sismo.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 10 m; β = 45°; x pé = 0 m; z base = 0 m |
| Solo | c' = 15 kPa; φ' = 25°; γ = 18 kN/m³ |
| Poropressão | Seco |
| Sobrecarga | q = 20 kPa; faixa de x = 10 m a 20 m |
| Superfície | Esfera: centro (2; 0; 14) m; R = 15 m |
| Malha | 50 × 50, sem refino de borda |

### Resultado esperado
**FS = 1.4972** (7 iterações; 972 colunas ativas; volume 1380.9 m³)

### Hipóteses
* **Carga:** `Q = q · área carregada da coluna`, vertical. Soma-se ao peso na força normal e na parcela solicitante.
* **Faixa:** só na crista (aqui, a partir de x = 10 m), com comprimento ilimitado na direção y. O Exemplo 14 usa uma carga de comprimento finito.
* **Poropressão:** a carga não a altera (condição drenada). Em argila saturada carregada depressa, a poropressão aumentaria.
* **Com sismo:** a sobrecarga também recebe a força horizontal `kh · Q`, no nível da crista.

### Atividade
1. Calcule o FS para `q` = 0, 10, 20 e 50 kPa. Os valores esperados são 1.6249, 1.5570, 1.4972 e 1.3532.
2. Com `q = 20 kPa`, use uma faixa de 3 m que começa em x = 10, 12, 14 e 17 m. Os valores esperados são 1.5555, 1.5537, 1.5819 e 1.6249. Por que a última posição não altera o FS? Veja o aviso.
3. Volte à faixa de 10 m a 20 m e use **Buscar superfície crítica**. O resultado deve ser FS = 1.3535. Para que lado a superfície se deslocou em relação à do Exemplo 5?
4. Acrescente `kh = 0.1`. O FS desta superfície deve ser 1.2934, e o da busca, 1.1686. Compare com o Exemplo 10.

### Conferência
Em argila com `φ = 0` e sem peso próprio, uma faixa carregada rompe por um círculo com centro sobre a sua borda quando `q = 5,52 · c` (Fellenius, 1927). O núcleo, com superfície cilíndrica, reproduz esse valor.

---

## Exemplo 12 — Caso publicado: camadas inclinadas (ACADS 1c)

**Objetivo:** analisar um talude com camadas inclinadas e comparar o FS com valores publicados.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 10 m; β = 26.565°; x pé = 30 m; z base = 25 m |
| Camada: Solo 1 | z_top = 35 m; c' = 0 kPa; φ' = 38°; γ = 19.5 kN/m³ |
| Camada: Solo 2 | topo por pontos (x; z), em m: (30; 25), (40; 27), (50; 29), (54; 31), (70; 31); c' = 5.3 kPa; φ' = 23°; γ = 19.5 kN/m³ |
| Camada: Solo 3 | topo por pontos (x; z), em m: (30; 25), (40; 27), (52; 24), (70; 24); c' = 7.2 kPa; φ' = 20°; γ = 19.5 kN/m³ |
| Poropressão | Seco |
| Superfície | Esfera: centro (33.63; 0; 43.94) m; R = 20.28 m |
| Malha | 50 × 50, sem refino de borda |

### Resultado esperado
**FS = 1.5157** (6 iterações; 770 colunas ativas; volume 1440.7 m³)

A superfície é a crítica da busca, com centro e raio arredondados.

### Topo por pontos
* **Pontos:** o topo é formado por trechos retos entre os pontos `(x; z)`. Antes do primeiro e depois do último, a cota é constante. Na direção y, o topo não varia.
* **Ordem:** as camadas são informadas de cima para baixo. Onde duas se cruzam, prevalece a de cima.
* **Fim de uma camada:** de x = 30 m a 40 m, os topos dos solos 2 e 3 coincidem. Nesse trecho, o solo 2 tem espessura zero: ele termina em x = 40 m.

### Comparação com a literatura
Problema 1(c) da ACADS (Giam e Donald, 1989):

| Análise (Bishop, superfície crítica) | Referência | GeoLEM3D |
| :--- | :---: | :---: |
| 2D, circular | 1.405 (Slide) | 1.403 |
| 3D, esférica | 1.519 (Slide3); 1.51 (Scoops3D e CLARA-W) | 1.515 |

* Os valores do Slide, do Scoops3D e do CLARA-W vêm do manual do Scoops3D (USGS, *Techniques and Methods* 14-A1); os do Slide3, do manual de verificação da Rocscience.
* O valor 2D do GeoLEM3D vem do núcleo, com superfície cilíndrica; essa opção não existe no site.

### Atividade
1. Use **Buscar superfície crítica**. O resultado deve ser FS = 1.5153, com malha mais fina que a do exemplo. Compare com a tabela.
2. Volte ao exemplo e dê ao solo 2 os parâmetros do solo 3. O FS deve ser 1.5003. Por que ele muda tão pouco? Na aba **Didático**, veja em quantas colunas a **Camada na base** é o solo 2.
3. Volte ao exemplo e troque os topos inclinados por horizontais: solo 2 em z = 29 m e solo 3 em z = 24 m. O FS deve ser 1.4821. Com 27 m e 26 m, deve ser 1.5723. O que se perde ao aproximar camadas inclinadas por horizontais?
4. Volte ao exemplo e use **↓** para passar o solo 2 para baixo do solo 3. O FS deve ser 1.6662, com um aviso. Que camada desapareceu da cena 3D, e por quê?

### Referências
* Giam, P. S. K.; Donald, I. B. (1989). *Example problems for testing soil slope stability programs*. Civil Engineering Research Report No. 8/1989, Monash University. O relatório não foi consultado; os dados vêm dos manuais abaixo. Confira o original antes de citá-lo.

---

## Exemplo 13 — Caso publicado: camadas inclinadas e sismo (ACADS 1d)

**Objetivo:** ver o efeito do sismo no talude do Exemplo 12 e comparar o FS com valores publicados.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 10 m; β = 26.565°; x pé = 30 m; z base = 25 m |
| Camada: Solo 1 | z_top = 35 m; c' = 0 kPa; φ' = 38°; γ = 19.5 kN/m³ |
| Camada: Solo 2 | topo por pontos (x; z), em m: (30; 25), (40; 27), (50; 29), (54; 31), (70; 31); c' = 5.3 kPa; φ' = 23°; γ = 19.5 kN/m³ |
| Camada: Solo 3 | topo por pontos (x; z), em m: (30; 25), (40; 27), (52; 24), (70; 24); c' = 7.2 kPa; φ' = 20°; γ = 19.5 kN/m³ |
| Poropressão | Seco |
| Sismo | kh = 0.15 |
| Superfície | Esfera: centro (34.02; 0; 44.5) m; R = 20.84 m |
| Malha | 50 × 50, sem refino de borda |

### Resultado esperado
**FS = 1.0918** (6 iterações; 776 colunas ativas; volume 1606.2 m³)

Sem sismo, na mesma superfície, FS = 1.5193. O site mostra os dois valores. A superfície é a crítica da busca, com centro e raio arredondados.

### Comparação com a literatura
Problema 1(d) da ACADS (Giam e Donald, 1989):

| Análise (Bishop, superfície crítica) | Referência | GeoLEM3D |
| :--- | :---: | :---: |
| 2D, circular | 1.014 (Slide) | 1.014 |
| 3D, esférica | 1.093 (Slide3); 1.09 (Scoops3D e CLARA-W) | 1.092 |

As fontes são as do Exemplo 12.

### Atividade
1. Use **Buscar superfície crítica**. O resultado deve ser FS = 1.0915. Compare a posição e o raio com os da busca do Exemplo 12: a superfície ficou maior ou menor?
2. Calcule o FS para `kh` = 0, 0.05, 0.1, 0.15 e 0.2. Os valores esperados são 1.5193, 1.3491, 1.2090, 1.0918 e 0.9925.
3. Por tentativas, encontre o `kh` que resulta em FS = 1 nesta superfície. O valor esperado é cerca de 0.196. Compare com o do Exemplo 10.
4. Escolha **Nível d'água por pontos**, com (30; 25) e (50; 31). O FS deve ser 0.8715, e sem sismo, 1.2324. Qual dos dois reduz mais o FS: a água ou o sismo?

### Referências
* Giam, P. S. K.; Donald, I. B. (1989). *Example problems for testing soil slope stability programs*. Civil Engineering Research Report No. 8/1989, Monash University. O relatório não foi consultado; os dados vêm dos manuais abaixo. Confira o original antes de citá-lo.

---

## Exemplo 14 — Caso publicado: sobrecarga retangular (Cheng et al., 2015)

**Objetivo:** ver o efeito 3D de uma carga de comprimento finito na crista e comparar o FS com valores publicados.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 6 m; β = 45°; x pé = 0 m; z base = 0 m |
| Solo | c' = 20 kPa; φ' = 20°; γ = 20 kN/m³ |
| Poropressão | Seco |
| Sobrecarga | q = 100 kPa; faixa de x = 7 m a 9 m; comprimento de 4 m, com centro em y = 0 m |
| Superfície | Elipsoide: centro (-0.79; 0; 11.3) m; rx = 11.3 m; ry = 5.65 m; rz = 11.3 m |
| Malha | 50 × 50, sem refino de borda |

### Resultado esperado
**FS = 1.5685** (7 iterações; 506 colunas ativas; volume 89.0 m³)

Sem a sobrecarga, FS = 2.2751 na mesma superfície. A superfície é próxima da crítica da busca, cujo FS é menor (ver a atividade).

### Carga de comprimento finito
* **Área carregada:** retângulo de 2 m × 4 m, a 1 m da crista. Colunas cortadas pela borda recebem só a parte coberta.
* **Busca:** a superfície é centrada na carga, porque nada mais varia na direção y.
* **Proporções do elipsoide:** a opção **Testar proporções do elipsoide** repete a busca com `ry/rx` = 0,5, 1, 1,5, 2 e 4 e fica com o menor FS. Se o mínimo cair em 0,5 ou 4, há um aviso.
* **Limitação:** o método considera só o equilíbrio na direção x. Com a carga fora do centro da cunha, a tendência de giro em planta é ignorada.

### Comparação com a literatura
Busca com a opção de proporções, para B = 2 m e comprimento L:

| L/B | L (m) | GeoLEM3D | Cheng et al. | FLAC3D |
| :---: | :---: | :---: | :---: | :---: |
| 10 | 20 | 1.294 | 1.278 | 1.26 |
| 4 | 8 | 1.399 | 1.466 | 1.41 |
| 2 | 4 | 1.557 | 1.706 | 1.60 |
| 1 | 2 | 1.751 | 2.080 | 1.71 |

* A coluna **Cheng et al.** é o método proposto no artigo; a **FLAC3D** é a redução de resistência feita pelos mesmos autores.
* A diferença para o FLAC3D é de até 2,7%. Com L/B = 1, os dois valores do artigo diferem entre si em cerca de 20%.

### Atividade
1. Com a mesma superfície, calcule o FS para comprimentos de 2, 4 e 8 m e, depois, com **Comprimento limitado em y** desligado. Os valores esperados são 1.7989, 1.5685, 1.4965 e 1.4965. Por que os dois últimos são iguais?
2. Volte a 4 m e mova o centro da carga para y = 0, 1, 2 e 3 m. Os valores esperados são 1.5685, 1.6289, 1.7833 e 1.9807.
3. Volte a y = 0. Ligue **Testar proporções do elipsoide** e use **Buscar superfície crítica**. O resultado deve ser FS = 1.5572, com malha mais fina que a do exemplo. Por que aparece um aviso?
4. Mude o tipo para **Esfera** e busque de novo. O resultado deve ser FS = 1.5868. Quanto se perde ao supor uma superfície esférica?

### Referência
* Cheng, Y. M.; Li, N.; Yang, X. Q. (2015). *Three-dimensional slope stability problem with a surcharge load*. Natural Hazards and Earth System Sciences, 15, 2227–2240. https://doi.org/10.5194/nhess-15-2227-2015

---

## Exemplo 15 — Talude com berma de 4 m

**Objetivo:** ver o ganho de estabilidade de uma berma e a mudança da superfície crítica.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | Face por pontos (x; z), em m: (0; 0), (5; 5), (9; 5), (14; 10) |
| Solo | c' = 15 kPa; φ' = 25°; γ = 18 kN/m³ |
| Poropressão | Seco |
| Superfície | Esfera: centro (1.0; 0; 20.75) m; R = 21.09 m |
| Malha | 50 × 50, sem refino de borda |

### Resultado esperado
**FS = 1.9095** (6 iterações; 604 colunas ativas; volume 1180.1 m³)

O solo e a altura são os do Exemplo 1. Os dois trechos da face continuam a 45°, separados por uma berma de 4 m na cota 5 m. A superfície é a crítica da busca, com centro e raio arredondados.

### Face por pontos
* Em **Talude → Face**, escolha **Por pontos (bermas)**. Os pontos vão do pé à crista.
* A face só pode subir ou ficar horizontal no sentido +x, sem trechos verticais. Além dos extremos, a cota é constante.

### Atividade
1. Use **Buscar superfície crítica** para bermas de 0, 2, 4 e 6 m, mudando o x dos dois últimos pontos. Os valores esperados são 1.4693, 1.6908, 1.9033 e 2.1138. O ganho por metro de berma é constante?
2. Compare com um talude sem berma e com a mesma inclinação média: **Altura e ângulo**, com H = 10 m e β = 35.5°. A busca deve resultar em FS = 1.7456. Por que ele é menor que o do talude com berma?
3. Mude a cota da berma de 4 m para 2 m e, depois, para 8 m, mantendo os trechos a 45°. A busca deve resultar em FS = 1.6565 e FS = 1.6452. Qual é a melhor cota para a berma neste caso?

---

## Exemplo 16 — Caso publicado: rebaixamento em três estágios (Pilarcitos)

**Objetivo:** analisar o rebaixamento rápido com resistência não drenada em uma barragem que rompeu.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | Face por pontos (x; z), em m: (0; 0), (44.2; 17.7), (62.5; 23.8) |
| Solo | c' = 0 kPa; φ' = 45°; γ = 21.2 kN/m³; c_R = 2.87 kPa; φ_R = 23° |
| Poropressão | Rebaixamento rápido em três estágios: nível inicial = 22 m; nível final = 11.3 m; γw = 9.81 kN/m³ |
| Superfície | Esfera: centro (25.32; 0; 58.91) m; R = 49.79 m |
| Malha | 50 × 50, sem refino de borda |

### Resultado esperado
**FS = 1.0701** (3 iterações; 294 colunas ativas; volume 2862.0 m³)

O site mostra o FS dos três estágios: 2.8361, 1.0740 e 1.0701. A superfície é a crítica da busca, com centro e raio arredondados.

### Método
Duncan, Wright e Wong (1990), adotado pelo USACE:

1. **Antes do rebaixamento:** com `c'` e `φ'`, calculam-se as tensões de adensamento na base das colunas.
2. **Logo após:** os solos com `c_R` e `φ_R`, obtidos em ensaio CU, usam a resistência não drenada, que depende dessas tensões.
3. **Verificação:** onde a resistência drenada, com o nível final, for menor, vale a drenada. O FS deste estágio é o da análise.

Solo sem `c_R` e `φ_R` é tratado como drenante. O método não combina com sismo e exige talude estável com o nível inicial.

### Comparação com a literatura
A barragem de Pilarcitos (EUA) rompeu em 1969, depois de o reservatório baixar 10,7 m em 43 dias.

| Análise (superfície crítica) | FS |
| :--- | :---: |
| Duncan, Wright e Wong (1990), 2D | 1.05 |
| GeoLEM3D, 2D circular | 1.04 |
| GeoLEM3D, 3D esférica | 1.068 |

O FS em 3D é maior que o 2D porque a superfície tem comprimento finito.

### Atividade
1. Use **Buscar superfície crítica**. O resultado deve ser FS = 1.0681.
2. Na superfície do exemplo, mude o modelo para **Rebaixamento rápido (tensões efetivas)**. O FS deve ser 1.4187. Um FS de 1,42 indicaria o risco de ruptura?
3. Volte aos três estágios e calcule o FS para `c_R` = 2.87, 10, 20 e 40 kPa. Os valores esperados são 1.0701, 1.3921, 1.7758 e 2.3491. Com `c_R` alto, os três estágios dão FS maior que as tensões efetivas: nenhum dos dois modos é sempre o mais conservador.
4. Calcule o FS para níveis finais de 18, 14.5, 11.3 e 5 m. Os valores esperados são 1.5549, 1.2086, 1.0701 e 1.0537.
5. Na aba **Didático**, compare a resistência não drenada e a drenada de uma coluna perto do pé e de outra perto da crista. Onde a drenada é menor?

### Referências
* Duncan, J. M.; Wright, S. G.; Wong, K. S. (1990). *Slope stability during rapid drawdown*. Proceedings of the H. Bolton Seed Memorial Symposium, 2, 235–272. O artigo não foi consultado; o FS e os parâmetros vêm de um exemplo do GeoStudio. Confira o original antes de citá-lo.
* *Rapid Drawdown Analysis using Strength Reduction* (ISSMGE, p. 829–832): geometria, peso específico e níveis d'água. https://www.issmge.org/uploads/publications/1/2/829-832.pdf
* USACE (2003). *Slope Stability*, EM 1110-2-1902, apêndice G.

---

## Exemplo 17 — Caso publicado: pilha em forma de cone truncado

**Objetivo:** analisar um talude com forma em planta e comparar com o talude reto de mesma seção.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 6 m; β = 26.565°; x pé = 0 m; z base = 0 m |
| Forma em planta | Arco convexo com raio da crista de 7.5 m |
| Solo | c' = 9.81 kPa; φ' = 20°; γ = 16.68 kN/m³ |
| Poropressão | Seco |
| Superfície | Esfera: centro (3.35; 0; 14.38) m; R = 14.38 m |
| Malha | 80 × 80, sem refino de borda |

### Resultado esperado
**FS = 2.0823** (5 iterações; 1324 colunas ativas; volume 291.6 m³)

A pilha é um cone truncado de 6 m de altura, com raio de 7,5 m no topo e de 19,5 m na base, e talude 1V:2H. A superfície é a crítica da busca, com a ruptura contida no cone e com centro e raio arredondados.

### Forma em planta
* Em **Talude → Forma em planta**, escolha canto ou arco, convexo (o maciço avança) ou côncavo (o maciço recua).
* A altura e o ângulo continuam sendo os da seção perpendicular à face.
* A superfície de ruptura fica no eixo de simetria (y0 = 0). A ruptura em um dos lados de um canto não é analisada; por isso, a busca calcula também o talude reto de mesma seção.

### Comparação com a literatura
| Análise (superfície crítica) | FS |
| :--- | :---: |
| Huang et al. (2002), métodos simplificados | 2.348 a 2.361 |
| Slide3, Bishop | 2.099 |
| GeoLEM3D | 2.081 |

O resultado concorda com o do Slide3. A causa da diferença dos dois programas em relação ao artigo não foi identificada.

### Atividade
1. Em **Limites da busca**, informe 0 em **Cota mais baixa, mín.**, para manter a ruptura dentro do cone, e use **Buscar superfície crítica**. Os valores esperados são FS = 2.0808 para o cone e FS = 2.0686 para o talude reto.
2. Apague o limite e repita a busca. O FS do cone cai para 2.0066, e o do talude reto, para 1.9810. Por onde passa a nova superfície?
3. Mude o raio da crista para 3, 7.5, 20 e 100 m, sem limites na busca. Os valores esperados são 2.0690, 2.0066, 1.9767 e 1.9760. Para que valor o FS tende quando o raio cresce? Diferenças menores que 1% são da ordem do erro da malha e da busca.
4. Mude a forma para **Canto convexo**, com ângulos de 135°, 90° e 60°. Os valores esperados são 2.0457, 2.4084 e 3.0888. Faça o mesmo com **Canto côncavo**, com 135° e 90°: 2.1211 e 2.6688.
5. Os cantos têm FS maior que o do talude reto. Em um aterro com canto de 90° e lados longos, onde se espera a ruptura? Que FS deve ser adotado?

### Referências
* Huang, C. C.; Tsai, C. C.; Chen, Y. H. (2002). *Generalized method for three-dimensional slope stability analysis*. Journal of Geotechnical and Geoenvironmental Engineering, 128(10), 836–848. O artigo não foi consultado; os dados e o FS vêm do manual do Slide3. Confira o original antes de citá-lo.
* Rocscience (Slide3). *Slope Stability Verification 2D Swept*, problema 10. https://www.rocscience.com/assets/verification-and-theory/Slide3/Slope-Stability-Verification-2D-Swept.pdf

---

## Exemplo 18 — Caso publicado: kh crítico (Loukidis et al., 2003)

**Objetivo:** encontrar o sismo que leva o talude a FS = 1 e ver o efeito do sismo vertical.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 25 m; β = 18.435°; x pé = 0 m; z base = 0 m |
| Solo | c' = 25 kPa; φ' = 30°; γ = 20 kN/m³ |
| Poropressão | Seco |
| Sismo | kh = 0.432 |
| kh crítico | Calcular, com kv/kh = 0 |
| Superfície | Esfera: centro (17.74; 0; 104.06) m; R = 107.39 m |
| Malha | 80 × 80, sem refino de borda |

### Resultado esperado
**FS = 1.0498** (4 iterações; 1138 colunas ativas; volume 62849.8 m³)

Sem sismo, FS = 2.7410. O `kh` crítico desta superfície é 0.4640.

### kh crítico
* É o coeficiente sísmico horizontal que leva o talude a FS = 1. Em **Sismo e sobrecarga**, marque **Calcular o kh crítico (FS = 1)**; o resultado não depende do `kh` informado.
* **Buscar menor kh crítico** procura a superfície mais desfavorável. Ela não é a mesma da busca sem sismo.
* Com FS = 1, as parcelas resistente e solicitante são proporcionais ao sismo. Por isso, o valor sai direto, sem tentativas.

### Sismo vertical
* A força é `V = kv · (W + Q)`, positiva para baixo. Ela entra na força normal e na parcela solicitante e não altera a poropressão.
* No site, informe `kv` sem sinal: o cálculo é feito para baixo e para cima, e vale o menor FS. No `kh` crítico, informe a relação `kv/kh`.

### Comparação com a literatura
O valor publicado é 2D. Os valores 2D do GeoLEM3D vêm do núcleo, com círculos que passam pelo pé; essa opção não existe no site.

| Condição | Método | Loukidis et al., 2D | GeoLEM3D, 2D | GeoLEM3D, 3D (busca) |
| :--- | :--- | :---: | :---: | :---: |
| Seco | Bishop | — | 0.426 | 0.463 |
| Seco | Spencer | 0.432 | 0.431 | 0.468 |
| ru = 0,5 | Bishop | — | 0.127 | 0.159 |
| ru = 0,5 | Spencer | 0.132 | 0.132 | 0.164 |

* O valor publicado usa o método de Spencer, e é com ele que o GeoLEM3D coincide. O de Bishop é um pouco menor, como no Slide, que dá FS = 0.991 com `kh = 0.432`.
* Em 3D, o `kh` crítico é maior, porque as laterais da cunha também resistem.

### Atividade
1. Use **Buscar menor kh crítico** com `kv/kh = 0`. O resultado deve ser kh = 0.4633. Repita com `ru = 0.5`: kh = 0.1593.
2. Volte ao solo seco e mude `kv/kh` para 0.25, 0.5 e 1, sem mudar a superfície. Os valores esperados são 0.4325, 0.4051 e 0.3594. Qual é o sentido mais desfavorável?
3. Com `kh = 0.432`, informe `kv = 0.1`. Os valores esperados são FS = 1.0913 para baixo e FS = 1.0047 para cima.
4. Carregue o Exemplo 1 e informe `kh = 0.1` e `kv = 0.05`. Os valores esperados são FS = 1.3735 para baixo e FS = 1.4064 para cima. Por que o sentido mais desfavorável mudou? Compare `c'/(γH)` nos dois casos.
5. Volte ao exemplo, sem `kv`, e mude o **Método** para Spencer: o `kh` crítico da superfície passa a 0.4716. Por que a diferença é pequena neste talude? Compare com o Exemplo 23.
6. Uma análise com FS menor que 1 durante o sismo significa ruptura do talude? O que o método pseudoestático deixa de considerar?

### Referências
* Loukidis, D.; Bandini, P.; Salgado, R. (2003). Stability of seismically loaded slopes using limit analysis. *Géotechnique*, 53(5), 463–479. O artigo foi consultado por meio do manual do Slide; confira o original antes de citá-lo.

---

## Exemplo 19 — Caso publicado: camada fraca (Fredlund e Krahn, 1977)

**Objetivo:** ver o que muda quando a ruptura acompanha uma camada fraca, em vez de atravessá-la.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 12.2 m; β = 26.565°; x pé = 0 m; z base = 0 m |
| Camada: Argila | z_top = 12.2 m; c' = 28.7 kPa; φ' = 20°; γ = 18.85 kN/m³ |
| Camada: Camada fraca | z_top = -0.61 m; c' = 0 kPa; φ' = 10°; γ = 18.85 kN/m³ |
| Limite inferior | Horizontal, z = -0.91 m |
| Poropressão | Seco |
| Superfície | Elipsoide: centro (6.1; 0; 21.3) m; rx = 24.4 m; ry = 79 m; rz = 24.4 m |
| Malha | 80 × 80, sem refino de borda |

### Resultado esperado
**FS = 1.6007** (6 iterações; 2768 colunas ativas; volume 13134.4 m³)

O talude é o do Exemplo 8, com uma camada de 30 cm, sem coesão e com `φ' = 10°`, apoiada em rocha.

### Limite inferior
* Em **Topo rochoso ou camada fraca**, marque **Limitar**. Onde a esfera ou o elipsoide passaria abaixo do limite, a ruptura o acompanha, com a resistência do solo logo acima.
* Para uma camada fraca, o limite é a base dela. Para um topo rochoso sem camada fraca, basta o limite.
* No trecho cortado, o braço de momento é `b = (z0 − z_base) / cos α`, em vez do raio da seção (Exemplo 6).
* O limite pode ser inclinado, por pontos. Acima de 15°, o método de Bishop tende a subestimar o FS, e o site avisa.

### Comparação com a literatura
Bishop 3D, com a cunha de mesmo volume:

| Condição | Lam e Fredlund (1993) | Hungr et al. (1989) | GeoLEM3D |
| :--- | :---: | :---: | :---: |
| Seco | 1.607 | 1.62 | 1.601 |
| Com nível d'água | 1.511 | 1.54 | 1.504 |

* Os artigos não informam a cota da camada. Ela foi lida na figura 17 de Lam e Fredlund, com a base a cerca de 0,9 m do pé. O semieixo `ry` foi obtido do volume da cunha: 79 m no caso seco (13 032 m³) e 99 m com água (16 290 m³).
* Em 2D, com a base da camada a 5 ft (1,52 m) do pé, como no manual do Slide, o núcleo dá `1.377`, `1.118` (`ru = 0,25`) e `1.237` (nível d'água), contra `1.377`, `1.124` e `1.248` de Fredlund e Krahn (1977). Essa opção não existe no site.

### Atividade
1. Acrescente uma terceira camada, **Base resistente**, com topo em z = -0.91 m e os parâmetros da argila, e desmarque **Limitar**. O FS sobe para 2.0785. Na aba **Didático**, veja a **Camada na base**: por que esse valor é contra a segurança?
2. Volte ao exemplo. Mantendo a espessura de 0,30 m, mude a base da camada para z = -0.30, -0.91 e -1.52 m (topo em 0.0, -0.61 e -1.22 m). Os valores esperados são 1.5111, 1.6007 e 1.7047. O que isso diz sobre a importância das sondagens?
3. Volte ao exemplo e desligue **Multicamadas**, mantendo o limite: a rocha continua lá, mas sem a camada fraca. O FS deve ser 2.2421.
4. Volte ao exemplo, escolha **Nível d'água por pontos**, com (0; 0) e (42.7; 6.1), e mude `ry` para 99 m. O FS deve ser 1.5042.
5. Volte ao exemplo, mude o tipo para **Esfera** e use **Buscar superfície crítica**. O resultado deve ser FS = 1.5163. Por que a esfera encontrada é bem maior que a cunha?

### Referências
* Fredlund, D. G.; Krahn, J. (1977). Comparison of slope stability methods of analysis. *Canadian Geotechnical Journal*, 14(3), 429–439.
* Hungr, O.; Salgado, F. M.; Byrne, P. M. (1989). Evaluation of a three-dimensional method of slope stability analysis. *Canadian Geotechnical Journal*, 26, 679–686.
* Lam, L.; Fredlund, D. G. (1993). A general limit equilibrium model for three-dimensional slope stability analysis. *Canadian Geotechnical Journal*, 30, 905–919.

---

## Exemplo 20 — Caso publicado: trinca de tração (ACADS 1b)

**Objetivo:** ver como uma trinca na crista, seca ou com água, altera o FS de um talude coesivo.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 10 m; β = 26.565°; x pé = 0 m; z base = 0 m |
| Solo | c' = 32 kPa; φ' = 10°; γ = 20 kN/m³ |
| Trinca de tração | Profundidade de 3.64 m; água em 100% da profundidade |
| Poropressão | Seco |
| Superfície | Esfera: centro (7; 0; 19.8) m; R = 23.1 m |
| Malha | 80 × 80, sem refino de borda |

### Resultado esperado
**FS = 1.7897** (4 iterações; 2460 colunas ativas; volume 4126.1 m³)

### Trinca de tração
* Em solo coesivo, a parte alta da cunha tende a ficar tracionada e pode abrir uma trinca. Ali não há resistência ao cisalhamento, e a água da chuva pode entrar e empurrar a cunha.
* Em **Trinca de tração**, marque **Incluir**. A superfície de ruptura termina na cota do fundo da trinca, e o solo além da parede sai do cálculo.
* A profundidade **Calculada** é `2c' / (γ · √Ka)`, com `Ka = tan²(45° − φ'/2)`. É a profundidade em que a tensão horizontal ativa se anula, no solo da crista.
* O empuxo da água é `E = 0,5 · γw · h²` por metro de parede, a `h/3` do fundo. Ele entra no momento motor e não depende do nível d'água do talude.

### Comparação com a literatura
Os valores publicados são 2D. Os valores 2D do GeoLEM3D vêm do núcleo, com busca; essa opção não existe no site.

| Condição | Publicado, 2D (Bishop) | GeoLEM3D, 2D | GeoLEM3D, 3D (busca) |
| :--- | :---: | :---: | :---: |
| Sem trinca | — | 1.681 | 1.910 |
| Trinca seca | — | 1.659 | 1.864 |
| Trinca cheia | 1.596 (Slide) | 1.593 | 1.789 |

* O manual do GeoStudio dá 1.664 e descreve a trinca como cheia, mas o valor coincide com o do cálculo com ela seca. A faixa publicada pela ACADS é de 1.65 a 1.70. A causa da diferença não foi confirmada.
* Não foi encontrado caso 3D publicado com trinca.

### Atividade
1. Mantendo a superfície, mude a água na trinca para 0, 25, 50, 75 e 100%. Os valores esperados são 1.8749, 1.8689, 1.8518, 1.8249 e 1.7897. Por que a queda é maior no fim?
2. Desmarque **Incluir**. O FS da mesma superfície sobe para 1.9190. Por que esse valor é contra a segurança?
3. Volte ao exemplo e use **Buscar superfície crítica**. O resultado deve ser FS = 1.7894.
4. Com a trinca seca, faça a busca para profundidades de 1, 2, 3, 3.64 e 5 m. Os valores esperados são 1.8714, 1.8539, 1.8540, 1.8638 e 1.9161. Por que uma trinca mais funda pode dar FS maior? O que isso diz sobre adotar só a profundidade calculada?
5. Carregue o Exemplo 1, inclua a trinca com profundidade calculada e água em 100%, e use a busca. O FS crítico passa de 1.4693, sem trinca, para 1.3324.

### Referências
* Craig, R. F. (1997). *Soil Mechanics*, 6ª ed. Citado no manual do GeoStudio para a profundidade da trinca.
* Giam, P. S. K.; Donald, I. B. (1989). *Example problems for testing soil slope stability programs*. Civil Engineering Research Report 8/1989, Monash University. Consultado por meio dos manuais do Slide e do GeoStudio; confira o original antes de citá-lo.

---

## Exemplo 21 — Caso publicado: sismo oblíquo (Wan et al., 2018)

**Objetivo:** ver como a direção do sismo em planta altera o FS e a direção de deslizamento.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 12.2 m; β = 26.565°; x pé = 12.2 m; z base = 12.2 m |
| Solo | c' = 29 kPa; φ' = 20°; γ = 18.8 kN/m³ |
| Poropressão | Seco |
| Sismo | kh = 0.2; ângulo em planta de 45° para +y |
| Superfície | Elipsoide: centro (20.3; 0; 36.34) m; rx = 27.32 m; ry = 30 m; rz = 27.32 m |
| Malha | 80 × 80, sem refino de borda |

### Resultado esperado
**FS = 1.5913** (5 iterações; 2508 colunas ativas; volume 6835.8 m³)

Direção de deslizamento: 15.5° para +y.

### Direção de deslizamento
* Com o sismo no sentido da descida, a massa desliza na direção x. Com o sismo oblíquo, ela se desvia, mas menos que o sismo, porque o peso continua a puxá-la para baixo no talude.
* Em **Sismo e sobrecarga**, informe o **Ângulo em planta**: 0° é o sentido da descida, e 90°, paralelo à crista. O lado (+y ou −y) só faz diferença quando há carga fora do centro da cunha.
* Todas as colunas deslizam na mesma direção, que é calculada junto com o FS: é aquela em que o momento transversal se anula. A inclinação `α` de cada coluna passa a ser medida nessa direção. As equações estão na aba **Didático**.
* Na cena 3D, a seta roxa é o sismo, e a rosa, a direção de deslizamento. A rotação em torno do eixo vertical não é verificada.

### Comparação com a literatura
O artigo usa o método de Spencer simplificado em 3D. Ele publica, em gráficos, a direção e a razão `F/F0`, em que `F0` é o FS com o sismo no sentido da descida. Os valores abaixo são os das superfícies críticas de cada caso.

| kh | Ângulo | F/F0 publicado | F/F0 GeoLEM3D | Direção publicada | Direção GeoLEM3D |
| :---: | :---: | :---: | :---: | :---: | :---: |
| 0.1 | 45° | 1.047 | 1.053 | 9.4° | 8.9° |
| 0.1 | 90° | 1.200 | 1.207 | 15.2° | 14.4° |
| 0.2 | 45° | 1.073 | 1.075 | 16.5° | 15.5° |
| 0.2 | 90° | 1.335 | 1.347 | 29.2° | 27.3° |
| 0.3 | 45° | 1.088 | 1.091 | 21.3° | 20.2° |
| 0.3 | 90° | 1.405 | 1.430 | 40.8° | 37.6° |

* O artigo não informa a superfície crítica nem `ry`. O valor `ry = 30 m` foi deduzido: com ele, um cálculo de Spencer à parte dá FS = 2.196 para o mesmo talude sem sismo, contra 2.199 no artigo. As superfícies vieram de uma busca feita à parte.
* A diferença vem sobretudo do método: um cálculo de Spencer feito à parte, com as mesmas hipóteses, ficou a até 0,5% em `F/F0` e 1,1° na direção.

### Atividade
1. Mantendo a superfície, mude o ângulo para 0, 30, 45, 60 e 90°. Os valores esperados de FS são 1.4790, 1.5276, 1.5913, 1.6866 e 2.0028, e os da direção, 0.0, 10.5, 15.5, 20.1 e 27.4 (em graus). Com 0°, o site não mostra a direção, porque o deslizamento é no sentido da descida. Por que o sentido da descida é o mais desfavorável?
2. Volte ao exemplo e mude o solo para `c' = 19 kPa` e `φ' = 20°`: FS = 1.3233. Com `c' = 24 kPa` e `φ' = 25°`: FS = 1.6862. A direção continua em 15.5° nos dois casos. O artigo chega à mesma conclusão. Como isso ajuda na retroanálise de uma ruptura?
3. Volte ao exemplo e use **Buscar superfície crítica**. O resultado deve ser FS = 1.5778, com direção de 16.5°. Com ângulo de 0°, a busca dá FS = 1.4617. Adotar o sismo oblíquo em projeto seria contra ou a favor da segurança?
4. Carregue o Exemplo 1 e inclua uma sobrecarga de 60 kPa, de x = 10 a 14 m, com comprimento de 4 m e centro em y = 4 m. O FS é 1.5673. Marque **Calcular a direção de deslizamento**: FS = 1.5670, com desvio de 1.2° para −y. Por que a massa vai para o lado oposto ao da carga?

### Referências
* Wan, Y.; Gao, Y.; Zhang, F. (2018). Stability Analysis of Three-Dimensional Slopes Considering the Earthquake Force Direction. *Mathematical Problems in Engineering*, 2018, 2381370. https://doi.org/10.1155/2018/2381370

---

## Exemplo 22 — Método de Spencer: camada fraca sobre rocha inclinada

**Objetivo:** comparar os métodos de Bishop e de Spencer quando a base da ruptura é íngreme.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 12.2 m; β = 26.565°; x pé = 0 m; z base = 0 m |
| Camada: Argila | z_top = 12.2 m; c' = 28.7 kPa; φ' = 20°; γ = 18.85 kN/m³ |
| Camada: Camada fraca | topo por pontos (x; z), em m: (-20; -8.5), (60; 20.6); c' = 0 kPa; φ' = 10°; γ = 18.85 kN/m³ |
| Limite inferior | Por pontos (x; z), em m: (-20; -8.8), (60; 20.3) |
| Poropressão | Seco |
| Método | Spencer |
| Superfície | Esfera: centro (17.94; 0; 38.7) m; R = 43.32 m |
| Malha | 66 × 52, sem refino de borda |

### Resultado esperado
**FS = 0.9706** (5 iterações; 1102 colunas ativas; volume 6004.7 m³)

FS de Bishop na mesma superfície: 0.9209. Inclinação das forças entre colunas: 9.8°.

O talude e a argila são os do Exemplo 19. A camada fraca, de 30 cm, acompanha uma rocha inclinada a 20°. O caso é didático e não vem da literatura.

### Os dois métodos
* **Bishop** equilibra os momentos e as forças verticais, e supõe que as forças entre colunas não têm componente vertical. As forças horizontais ficam sem equilíbrio.
* **Spencer** equilibra também as forças horizontais. Todas as forças entre colunas têm a mesma inclinação `δ`, que é calculada junto com o FS.
* Em solo homogêneo, com esfera, os dois valores costumam ser quase iguais: no Exemplo 1, 1.6221 por Spencer e 1.6249 por Bishop. Quando boa parte da base é plana e íngreme, eles se afastam.
* Escolha o método na seção **Método de cálculo**. As equações, com a normal e a força entre colunas de cada coluna, estão na aba **Didático**.
* Em talude íngreme com solo coesivo, Spencer pode não ter solução, por causa da tração junto à crista. O site avisa, e uma trinca de tração costuma resolver.

### Efeito da inclinação da rocha
Menor FS de cada método, com **Buscar superfície crítica** e a camada fraca sempre 30 cm acima da rocha:

| Inclinação | Pontos da rocha (x; z), em m | Bishop | Spencer | Diferença |
| :---: | :--- | :---: | :---: | :---: |
| 10° | (-20; -5), (60; 9.1) | 1.46 | 1.45 | menor que 1% |
| 20° | (-20; -8.8), (60; 20.3) | 0.90 | 0.97 | +7% |
| 30° | (-20; -13), (60; 33.2) | 0.90 | 1.22 | +35% |

Nestas buscas, o FS de Spencer pode variar na terceira casa decimal de um computador para outro, porque muitas superfícies têm FS quase igual.

O método foi validado com casos publicados em que os dois FS são conhecidos, entre eles a barragem de Talbingo (ver a decisão D046, em `DECISOES.md`).

### Atividade
1. Mude o método para **Bishop simplificado**. O FS deve ser 0.9209, com um aviso. Qual dos dois valores é mais conservador?
2. Volte ao exemplo e use **Buscar superfície crítica** com cada método: FS de cerca de 0.97 por Spencer e de 0.90 por Bishop. As superfícies críticas são a mesma?
3. Volte ao exemplo e desligue **Multicamadas**, mantendo a rocha. Na busca, FS = 2.6431 por Spencer e FS = 2.6586 por Bishop. Por que a diferença quase desaparece sem a camada fraca?
4. Volte ao exemplo e inclua um sismo com `kh = 0.1`. O FS deve ser 0.7954, contra 0.7142 por Bishop. A diferença entre os métodos aumenta ou diminui?
5. Carregue o Exemplo 1 e mude o ângulo para 60°, `c'` para 20 kPa e `φ'` para 20°. A busca com Bishop dá FS = 1.2409; com Spencer, não há solução. Inclua a **Trinca de tração**, seca e com a profundidade calculada, e repita a busca com Spencer: FS = 1.1439. O que o primeiro valor deixava de considerar?

### Referências
* Spencer, E. (1967). A method of analysis of the stability of embankments assuming parallel inter-slice forces. *Géotechnique*, 17(1), 11–26.
* Zhang, X. (1988). Three-dimensional stability analysis of concave slopes in plan view. *Journal of Geotechnical Engineering*, 114(6), 658–671.
* Rocscience. *Slide2 Slope Stability Verification Manual*, problemas 6, 21 e 22. https://www.rocscience.com/assets/verification-and-theory/Slide2/Slide_SlopeStabilityVerification.pdf
* Os artigos de Spencer e de Zhang não foram consultados no original; confira-os antes de citá-los.

---

## Exemplo 23 — kh crítico por Spencer: camada fraca sobre rocha inclinada

**Objetivo:** comparar o kh crítico dos dois métodos quando a base da ruptura é inclinada.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 12.2 m; β = 26.565°; x pé = 0 m; z base = 0 m |
| Camada: Argila | z_top = 12.2 m; c' = 28.7 kPa; φ' = 20°; γ = 18.85 kN/m³ |
| Camada: Camada fraca | topo por pontos (x; z), em m: (-20; -6.6), (60; 14.8); c' = 0 kPa; φ' = 10°; γ = 18.85 kN/m³ |
| Limite inferior | Por pontos (x; z), em m: (-20; -6.9), (60; 14.5) |
| Poropressão | Seco |
| Sismo | kh = 0.05 |
| kh crítico | Calcular, com kv/kh = 0 |
| Método | Spencer |
| Superfície | Esfera: centro (19.55; 0; 38) m; R = 44.7 m |
| Malha | 62 × 50, sem refino de borda |

### Resultado esperado
**FS = 1.0288** (5 iterações; 1346 colunas ativas; volume 12168.5 m³)

FS de Bishop na mesma superfície: 0.9963. O `kh` crítico é 0.0607 por Spencer e 0.0488 por Bishop.

O talude e os solos são os do Exemplo 22, com a rocha a 15°. O caso é didático e não vem da literatura.

### O que muda com o método
* Com `kh = 0.05`, Bishop indica ruptura, e Spencer, não. O `kh` está entre os dois valores críticos.
* O `kh` crítico é mais sensível ao método que o FS. Sem sismo, os FS desta superfície são 1.1939 por Spencer e 1.1862 por Bishop, menos de 1% de diferença. Com o FS estático perto de 1, pouca força basta para levar o talude à ruptura, e uma diferença pequena no FS muda muito esse `kh`.
* O site calcula o `kh` crítico pelo método escolhido. Com Spencer, mostra também o de Bishop e a inclinação `δ` das forças entre colunas.
* Nem toda superfície tem solução de Spencer com FS = 1. Nesse caso, o site informa o motivo e não troca de método.

### Efeito da inclinação da rocha
Menor `kh` crítico de cada método, com **Buscar menor kh crítico** e a camada fraca sempre 30 cm acima da rocha:

| Inclinação | Pontos da rocha (x; z), em m | Bishop | Spencer | Diferença |
| :---: | :--- | :---: | :---: | :---: |
| 5° | (-20; -2.5), (60; 4.5) | 0.157 | 0.158 | +0% |
| 10° | (-20; -5), (60; 9.1) | 0.123 | 0.135 | +10% |
| 15° | (-20; -6.9), (60; 14.5) | 0.050 | 0.062 | +25% |

A validação do método, com o caso publicado de Loukidis et al. (2003), está no Exemplo 18.

### Atividade
1. Informe `kh = 0.0607`. O FS deve ser 0.9999. Por que ele não é exatamente 1?
2. Mude o método para **Bishop simplificado** e use **Buscar menor kh crítico**: kh = 0.050, contra 0.062 por Spencer. Qual é o mais conservador? Isso o torna o mais correto?
3. Volte ao exemplo e mude a relação `kv/kh` para 0.5. O `kh` crítico da superfície deve ser 0.0593, com `kv` para baixo. Compare com o Exemplo 18, em que o sentido mais desfavorável é para cima.
4. Volte ao exemplo e desligue **Multicamadas**, mantendo a rocha. Na busca, kh = 0.506 por Spencer e kh = 0.510 por Bishop. Por que os dois métodos se aproximam?

### Referências
* Spencer, E. (1967). A method of analysis of the stability of embankments assuming parallel inter-slice forces. *Géotechnique*, 17(1), 11–26. O artigo não foi consultado no original; confira-o antes de citá-lo.

---

## Exemplo 24 — Talude íngreme com sismo: kh crítico e busca

**Objetivo:** encontrar o menor kh crítico de um talude de 60° e comparar o FS com um ábaco 3D publicado.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 10 m; β = 60°; x pé = 0 m; z base = 0 m |
| Solo | c' = 20 kPa; φ' = 20°; γ = 18 kN/m³ |
| Poropressão | Seco |
| Sismo | kh = 0.15 |
| kh crítico | Calcular, com kv/kh = 0 |
| Superfície | Esfera: centro (-4.47; 0; 16.64) m; R = 17.23 m |
| Malha | 80 × 58, sem refino de borda |

### Resultado esperado
**FS = 1.0555** (6 iterações; 802 colunas ativas; volume 665.5 m³)

Sem sismo, FS = 1.2680 na mesma superfície. O `kh` crítico dela é 0.1972.

O site avisa que há massas separadas: a superfície aflora no pé e volta a passar sob o terreno, à frente dele. Só a massa do talude entra no cálculo.

### Por que a busca importa
| Superfície | Centro (x; z) e R, em m | FS sem sismo | kh crítico |
| :--- | :--- | :---: | :---: |
| Sai na face, logo acima do pé | (-1.3; 12.31); 12.31 | 1.2736 | 0.2191 |
| Aflora no pé (exemplo) | (-4.47; 16.64); 17.23 | 1.2680 | 0.1972 |

* As duas têm quase o mesmo FS sem sismo, mas o `kh` crítico da primeira é cerca de 11% maior. Adotá-la seria contra a segurança.
* Até a versão 0.21.1, a busca do menor `kh` crítico no site parava perto da primeira.
* Com o FS, a diferença é menor. Em talude íngreme, confira sempre a busca com outras superfícies pelo pé.

### Comparação com a literatura
Michalowski e Martel (2011) usam análise limite em 3D, com a largura da ruptura limitada a B.

| Caso | B/H | Publicado | GeoLEM3D, busca sem limite de largura | Largura da cunha |
| :--- | :---: | :---: | :---: | :---: |
| Este talude, kh = 0,2 | 2 | 0.98 (ábaco, leitura aproximada) | 0.999 | 2,15·H |
| 45°, H = 15 m, c' = 40 kPa, φ' = 20°, γ = 18 kN/m³, kh = 0,2 | 2 | 1.42 | 1.386 | 2,86·H |

* Com a largura limitada a 2·H, na seção de busca do site, o caso de 45° dá 1.425. O Exemplo 25 trata disso.
* Quanto mais estreita a ruptura, maior o FS, porque as laterais resistem mais.

### Atividade
1. Use **Buscar menor kh crítico**: kh = 0.195. Clique em **Aplicar**. A malha fica mais fina que a do exemplo; por que o `kh` muda um pouco?
2. Informe a primeira superfície da tabela, com a malha do exemplo, e confira o `kh` crítico.
3. Volte ao exemplo, informe `kh = 0.2` e use a busca do FS: FS = 0.9990. Com `kh = 0.15`, FS = 1.0551.
4. Mude o método para **Spencer** e busque o menor `kh` crítico: kh = 0.194. Por que os dois métodos quase coincidem aqui, ao contrário do Exemplo 23?
5. Monte o caso de 45° da tabela e use a busca do FS: FS = 1.3860. O projeto é uma escavação com 30 m de largura. O valor do site é a favor ou contra a segurança?

### Referências
* Michalowski, R. L.; Martel, T. (2011). Stability charts for 3D failures of steep slopes subjected to seismic excitation. *Journal of Geotechnical and Geoenvironmental Engineering*, 137(2), 183–189.

---

## Exemplo 25 — Caso publicado: escavação de 30 m de largura, com sismo

**Objetivo:** ver como a largura disponível para a ruptura muda o FS e comparar com um caso 3D publicado.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 15 m; β = 45°; x pé = 0 m; z base = 0 m |
| Solo | c' = 40 kPa; φ' = 20°; γ = 18 kN/m³ |
| Poropressão | Seco |
| Sismo | kh = 0.2 |
| Superfície | Elipsoide: centro (0.69; 0; 22.82) m; rx = 22.83 m; ry = 20.6 m; rz = 22.83 m |
| Malha | 80 × 56, sem refino de borda |
| Busca | Largura máxima da ruptura de 30 m |

### Resultado esperado
**FS = 1.4250** (6 iterações; 1222 colunas ativas; volume 2435.4 m³)

O talude fica entre duas formações rochosas a 30 m uma da outra, e a ruptura não pode ser mais larga que isso. O valor publicado é **1.42**, de um ábaco. A superfície é a crítica da busca com essa largura, com centro e semieixos arredondados.

### Largura máxima da ruptura
* Fica em **Busca da Superfície Crítica**. A busca usa elipsoides com `rx = rz` e `ry` de até `rx`. Nas larguras de 45 e 75 m, um trecho central de seção constante completa a largura (Exemplo 26).
* Ela não altera o cálculo de uma só superfície: use a busca e, depois, **Aplicar**.

| Largura máxima (m) | B/H | FS da busca | Largura da cunha (m) |
| :---: | :---: | :---: | :---: |
| 15 | 1 | 1.662 | 15.0 |
| 22.5 | 1,5 | 1.493 | 22.5 |
| 30 | 2 | 1.425 | 30.0 |
| 45 | 3 | 1.333 | 45.0 |
| 75 | 5 | 1.267 | 75.0 |
| Sem limite, com esfera | — | 1.386 | 42.9 |

* **Estreita:** as laterais resistem mais, e o FS sobe. Usar o valor sem limite seria a favor da segurança.
* **Larga:** o FS fica menor que o da esfera. Em um talude longo, o valor da esfera seria contra a segurança.
* **Muito larga:** o artigo estima 1.18 em deformação plana (2D). Mesmo com 5·H, as pontas ainda resistem, e o FS fica acima desse valor.

### Atividade
1. Use **Buscar superfície crítica** com as larguras da tabela. Entre quais larguras o FS muda mais?
2. Apague a largura, escolha a superfície **Esfera** e busque de novo: FS = 1.3860. Por que o valor fica entre os de 30 e de 45 m?
3. Volte ao exemplo, desligue o sismo e busque com 30 m: FS = 1.8334. O artigo cita 1.82, de outro ábaco.
4. Mude o método para **Spencer**, com `kh = 0.2` e 30 m: FS = 1.4269. O método importa neste caso?
5. Depois de **Aplicar** as superfícies de 15 e de 75 m, compare a cena 3D vista de frente. O que muda na forma da cunha?

### Referências
* Michalowski, R. L.; Martel, T. (2011). Stability charts for 3D failures of steep slopes subjected to seismic excitation. *Journal of Geotechnical and Geoenvironmental Engineering*, 137(2), 183–189.

---

## Exemplo 26 — Caso publicado: ruptura larga em talude longo, com sismo

**Objetivo:** ver como o FS de uma ruptura larga se aproxima do caso 2D e comparar com um ábaco 3D publicado.

### Entradas
| Entrada | Valor |
| :--- | :--- |
| Talude | H = 10 m; β = 60°; x pé = 0 m; z base = 0 m |
| Solo | c' = 26.2 kPa; φ' = 20°; γ = 18 kN/m³ |
| Poropressão | Seco |
| Sismo | kh = 0.2 |
| Superfície | Elipsoide: centro (-3.15; 0; 14.27) m; rx = 14.62 m; ry = 14.62 m; rz = 14.62 m; trecho central de 28.4 m |
| Malha | 80 × 76, sem refino de borda |
| Busca | Largura máxima da ruptura de 50 m |

### Resultado esperado
**FS = 1.0738** (6 iterações; 1588 colunas ativas; volume 1877.6 m³)

Os dados correspondem a `c'/(γ·H·tan φ') = 0,4`, um dos ábacos do artigo. Para uma ruptura de 5·H, ele dá `FS/tan φ'` de cerca de 2,92, ou seja, **FS de cerca de 1.06**. A leitura na figura tem precisão de cerca de 0,05 em `FS/tan φ'`.

### Trecho central
* Uma ruptura muito larga não se parece com uma esfera: no meio, todas as seções são iguais. O programa representa isso com um cilindro entre duas metades de elipsoide.
* No trecho central, cada metro de talude se comporta como no caso 2D. As pontas acrescentam resistência, cujo peso diminui quando a ruptura se alarga.
* O comprimento fica em **Superfície de Ruptura → Trecho central em y**. Na busca com **Largura máxima da ruptura**, ele é calculado: as pontas crescem até `ry = rx`, e o trecho central completa a largura.

| Largura máxima (m) | B/H | FS da busca | Trecho central (m) | FS do ábaco |
| :---: | :---: | :---: | :---: | :---: |
| 20 | 2 | 1.181 | 3.7 | 1.18 |
| 30 | 3 | 1.123 | 11.4 | 1.11 |
| 50 | 5 | 1.074 | 28.4 | 1.06 |
| 100 | 10 | 1.042 | 76.4 | — |

* O caso 2D deste talude tem FS de 1.01 (Bishop, círculo pelo pé).
* A busca com **Esfera**, sem largura máxima, dá FS = 1.1845, com 24.2 m de largura. Em um talude longo, esse valor seria **contra a segurança**.

### Atividade
1. Repita as buscas da tabela e faça um gráfico do FS pela largura. Para que valor ele tende?
2. Mantenha a superfície do exemplo e zere o **Trecho central em y**: qual é a variação do FS? Por que ele aumenta?
3. Na aba **Didático**, compare uma coluna do trecho central com uma da ponta, na mesma posição `x`. O que muda no braço de momento e em `cos θ`?
4. Mude o método para **Spencer** e busque com 50 m: FS = 1.0696. A diferença em relação a Bishop é maior ou menor que o efeito da largura?

### Referências
* Michalowski, R. L.; Martel, T. (2011). Stability charts for 3D failures of steep slopes subjected to seismic excitation. *Journal of Geotechnical and Geoenvironmental Engineering*, 137(2), 183–189.
* Michalowski, R. L.; Drescher, A. (2009). Three-dimensional stability of slopes and excavations. *Géotechnique*, 59(10), 839–850.
