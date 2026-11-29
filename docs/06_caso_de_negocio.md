# Caso de negocio: priorizar la fiscalización de depósitos de relaves

**Para:** equipos de fiscalización (Sernageomin, SMA), consultoras ambientales y geotécnicas, y áreas de cierre de faenas en mineras.

**Problema.** Chile registra 839 depósitos de relaves, 455 de ellos abandonados y 226 inactivos. Los recursos de inspección son limitados y la información está dispersa en cinco fuentes. No hay un criterio público, reproducible y comparable para decidir por cuál empezar.

**Qué entrega este observatorio.** Un ranking de 831 depósitos por **exposición** (amenaza sísmica, población cercana, cercanía a cursos de agua, magnitud y estado), con la incertidumbre de cada puesto, una ficha con las cifras del registro y el mapa para filtrar por región y estado.

**Cómo se usa.**
1. Filtrar por región y estado y tomar los primeros puestos como lista de partida para inspección.
2. Priorizar entre los de intervalo estrecho (el puesto es estable ante cambios metodológicos) y revisar aparte los de intervalo ancho.
3. Abrir la ficha para llevar al terreno las cifras y sus fuentes.

**Qué no es.** No estima probabilidad de falla ni juzga a las empresas: los nombres y RUT vienen del catastro público y un puesto alto describe el entorno del depósito, no la gestión de su dueño. Falta estabilidad física, que solo se obtiene con ingeniería de detalle.

**Hallazgos honestos.**
- El ranking cambia poco al quitar amenaza sísmica, magnitud, agua o población (correlación ≥ 0,89), pero sí al quitar el estado (0,62): abandonados e inactivos dominan el puesto alto.
- Contra los casos históricos, El Cobre (1965) queda entre el 8 % y el 43 % más expuesto según el depósito, y Las Palmas (2010) en el percentil 33. El índice mide la exposición de hoy, no reproduce las condiciones de entonces.

**Costo.** Cero en infraestructura: corre en Databricks Free Edition. Actualizar los datos es ejecutar un Job semanal.
