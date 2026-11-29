# Fuentes de datos

Verificadas el 28-nov-2026. Los archivos descargados viven en `data/raw/` (ignorado por git); cada carpeta lleva un `manifest.json` con URL, sha256 y tamaño.

| Fuente | Qué aporta | Acceso | Notas |
|---|---|---|---|
| Catastro de Relaves 2025, Sernageomin (FeatureServer GeoIDE MINVU) | 839 depósitos: empresa, estado, tipo, método constructivo, tonelaje y volumen, comuna, coordenadas | API REST ArcGIS, `outSR=4326`, paginación de 2.000 | Nativo EPSG:3857; WGS84 huso 19S en los atributos. Ver `relaves.ingest.catastro` |
| WorldPop Chile 2025, 100 m (R2025A v1, constrained) | Población por píxel para contar habitantes en un radio | GeoTIFF, 62,5 MB. sha256 `2c4ab260…fec2953` | Raster EPSG:4326 |
| HydroRIVERS v10, Sudamérica | Red de cursos de agua con orden de Strahler y caudal medio | Shapefile en zip, 95,3 MB. sha256 `38bfdcdf…cc7d5` | El zip trae un PDF y la carpeta `HydroRIVERS_v10_sa_shp/`. Se recorta al bbox de Chile (133.094 tramos). No incluye quebradas pequeñas ni secas |
| USGS FDSN Event API | Sismos M6+ en Chile desde 1960 | GeoJSON, 435 eventos (incluye 1960 M9.5, 2010 M8.8) | Sin clave. Complemento: el índice usa NCh433, no el conteo de sismos |
| Cochilco, Anuario de Estadísticas 2000-2025 (xlsx) | Producción de cobre por faena y división | xlsx de 0,9 MB. sha256 `80d620da…c1b45` | Hoja `Tabla 2.3`, fila de encabezado con los años. Ver abajo |
| Zonificación sísmica NCh433 | Zona 1, 2 o 3 por comuna | Semilla `data/semillas/nch433_zonas_comuna.csv` (70 comunas del catastro) | NCh433 Of.1996 Mod.2009 (DS 61/2011, texto refundido). Ver sección "Semilla NCh433" |

## Cochilco: lectura de `Tabla 2.3`

- Unidad: miles de toneladas de cobre fino. El campo `unit` es `kt Cu fino`.
- La tabla mezcla empresas (por ejemplo `CODELCO`) y divisiones o faenas (por ejemplo `División El Teniente`) en la misma columna. `read_cochilco` no las separa: devuelve el nombre de la fila, sin la nota al pie `(n)`, tanto en `company` como en `mine`. La unión con el catastro se hace por nombre normalizado en el pipeline SQL de Lakeflow (Task 7).
- Se leen solo las filas hasta `TOTAL PRODUCCIÓN`. Las celdas vacías no generan fila.
- Cochilco no cubre oro ni minería pequeña, así que la tasa de match con el catastro será baja, sobre todo en depósitos abandonados.

## Semilla NCh433: `nch433_zonas_comuna.csv`

Fuente: NCh433 Of.1996 Mod.2009 con DS 61/2011 (texto refundido, 77 páginas), [PDF en ingenieria-civil.github.io](https://ingenieria-civil.github.io/chile/normas/00-NCh-433-Of-1996-Mod-2009-DS-61-2011-refundido.pdf), leído el 28-nov-2026. Valores de aceleración efectiva: zona 1 = 0,20 g, zona 2 = 0,30 g, zona 3 = 0,40 g (Task 7).

- **`tabla_4_1` (51 comunas, regiones IV a VII y Metropolitana):** copiadas de la Tabla 4.1, columna por columna, con la tabla renderizada como imagen para no perder las columnas. Coquimbo completa es zona 3. En Valparaíso, Los Andes y San Esteban son zona 2 (Calle Larga también, pero no está en el catastro). En O'Higgins son zona 2 Rancagua, Doñihue, Machalí y Requínoa, y zona 3 Las Cabras, Pichidegua y Litueche. En la Metropolitana son zona 3 Lampa, Tiltil, Melipilla, Alhué y Curacaví, y zona 2 el resto. Pencahue (Las Palmas) y Constitución, Empedrado y Chanco son zona 3.
- **`figura_4_1` (19 comunas, regiones I a III y XI):** la norma no da tabla para estas regiones, solo bandas longitudinales en la Figura 4.1 a) (I, II, III) y 4.1 c) (XI). Procedimiento: se georreferenció la figura con las graduaciones del marco y las ciudades de referencia (Arica, Iquique, Calama, Antofagasta, Copiapó, Vallenar), se trazaron a mano las dos líneas de límite (3|2 y 2|1) y se clasificó cada depósito del catastro. La comuna recibe la zona de su centroide de depósitos (regla del plan).
- **Incertidumbre de la lectura de figura (±0,1° de longitud, unos 10 km):** la línea 3|2 queda en torno a 69,5° O entre 20,6° S y 25,4° S; la 2|1 en torno a 68,5° a 68,7° O. Comunas cuyos depósitos quedan a menos de 0,15° de una línea o se reparten entre dos zonas:
  - Antofagasta: 7 depósitos en zona 3 y 7 en zona 2; centroide en zona 3.
  - Sierra Gorda: 12 depósitos en zona 2, a unos 0,1° de la línea 3|2.
  - Pozo Almonte: 3 depósitos en zona 3, a unos 0,1° de la línea 3|2.
  - Diego de Almagro: 15 depósitos en zona 3, 5 en zona 2 y 1 en zona 1.
  - Pica y Calama: mayoría en zona 2, con 1 depósito en zona 1 cada una.
  - Copiapó y Tierra Amarilla: casi todo zona 3, con 2 y 4 depósitos en zona 2.
- **Aysén (Coihaique, Chile Chico, Río Ibáñez):** zona 1. Los tres quedan al este de las dos líneas de la Figura 4.1 c) con más de 1° de margen.
- Limitación conocida: una comuna con depósitos en dos zonas queda con una sola zona. Es la simplificación "NCh433 por comuna" declarada en el alcance.
