# Metodología

Índice compuesto de **exposición** (no de probabilidad de falla) construido siguiendo las diez etapas del Handbook on Constructing Composite Indicators (OECD/JRC), con GISTM como marco de consecuencias.

## Las diez etapas y lo implementado

| # | Etapa OECD/JRC | Implementación |
|---|---|---|
| 1 | Marco teórico | Exposición multiamenaza: qué está expuesto si ocurriera un evento. Consecuencias según GISTM (población aguas abajo, cursos de agua, magnitud del depósito). Fuera de alcance: estabilidad física y probabilidad de falla |
| 2 | Selección de datos | Cinco indicadores desde fuentes públicas ([fuentes](02_fuentes.md)): zona sísmica NCh433, población en radio (WorldPop), distancia a cursos de agua (HydroRIVERS), magnitud (tonelaje autorizado) y estado (catastro) |
| 3 | Imputación | `magnitude_t` = tonelaje autorizado si es > 0; si no, mediana del mismo `deposit_type`; si el tipo no tiene datos, mediana global. 54 de 831 depósitos imputados, marcados con `magnitude_imputed` en API, mapa y ficha |
| 4 | Análisis multivariado | Matriz de correlación de Spearman entre indicadores (`gold_indicator_correlation`). Correlaciones bajas en general (|ρ| ≤ 0,19) salvo estado–magnitud (ρ = −0,41): los depósitos abandonados tienden a ser menores |
| 5 | Normalización | Escenario base: min–max a [0, 1]. Alternativas en la incertidumbre: z-score reescalado y percentil |
| 6 | Ponderación y agregación | Base: pesos iguales (0,2 por indicador) y media aritmética. Alternativa: media geométrica con desplazamiento de 0,01. Resultado de 0 a 100 |
| 7 | Incertidumbre y sensibilidad | 1.000 escenarios Monte Carlo (semilla 20261127) variando normalización, pesos (Dirichlet 5), agregación, radio de población (2/5/10 km), decaimiento fluvial (2.000/5.000/10.000 m) y fuente de magnitud (tonelaje/volumen). Por depósito: puesto base, mediana, p05, p95 y fracción de escenarios en el top 50. Sensibilidad quitando un indicador por vez (abajo) |
| 8 | Vuelta a los datos | Validación con Las Palmas (2010) y El Cobre (1965) sin ajustar pesos ([validación](05_validacion.md)) |
| 9 | Vínculos con otros indicadores | Agrupamiento espacial HDBSCAN (distancia haversine, tamaño mínimo 5): 68 grupos y 195 depósitos aislados |
| 10 | Visualización | Mapa pydeck, ranking con intervalos, ficha por depósito y API ([arquitectura](04_arquitectura.md)) |

## Indicadores y valores fijados

| Indicador | Fórmula | Fuente |
|---|---|---|
| Sísmico | `seismic_ao_g`: zona 1 = 0,20 g, zona 2 = 0,30 g, zona 3 = 0,40 g | NCh433 por comuna (semilla) |
| Población | `log1p(pop_5km)` | WorldPop 2025, 100 m |
| Agua | `exp(-distancia_río_m / 5000)` | HydroRIVERS v10 |
| Magnitud | `log1p(magnitude_t)` | Catastro Sernageomin |
| Estado | ABANDONADO 1,00; INACTIVO y EN REVISION 0,67; ACTIVO y EN CONSTRUCCION 0,33 | Catastro Sernageomin |

Calidad de datos (pipeline `relaves_silver_gold`): los 839 registros quedan 831 en silver y 8 en cuarentena (`eliminado`); expectations con `FAIL UPDATE` sobre nulos, estados, comunas fuera de la semilla y conteos entre capas.

## Sensibilidad quitando un indicador

Correlación de Spearman del índice resultante contra el base, repartiendo el peso en partes iguales entre los cuatro restantes:

| Indicador quitado | Spearman vs. base |
|---|---|
| Sísmico | 0,970 |
| Magnitud | 0,960 |
| Agua | 0,924 |
| Población | 0,895 |
| **Estado** | **0,616** |

El ranking es robusto a quitar cualquiera de los otros cuatro y sensible al indicador de estado. Es una elección del modelo que conviene discutir con quien use el ranking: refleja que abandonados e inactivos concentran la prioridad de fiscalización.

## Match con Cochilco

7,2 % de los depósitos rankeados (60 de 831) coinciden por nombre normalizado de empresa con Cochilco; 4,2 % entre los abandonados. Es baja a propósito de la fuente: Cochilco cubre producción de cobre de empresas medianas y grandes, no la minería pequeña ni los depósitos históricos. Cochilco no entra al índice.

## Limitaciones

- La zona sísmica es por comuna: una comuna con depósitos en dos zonas queda con una sola. En las regiones I a III y XI la zona sale de leer la figura de la norma (±0,1°), no de una tabla.
- 54 magnitudes imputadas por mediana de tipo.
- HydroRIVERS no incluye quebradas pequeñas ni secas: la cercanía a cursos de agua puede subestimarse en el norte.
- Sin estabilidad física (factor de seguridad, método constructivo validado) no hay probabilidad de falla.
- El índice mide exposición actual; no reconstruye las condiciones de 1965 ni de 2010.
