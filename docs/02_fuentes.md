# Fuentes de datos

Verificadas el 28-nov-2026. Los archivos descargados viven en `data/raw/` (ignorado por git); cada carpeta lleva un `manifest.json` con URL, sha256 y tamaño.

| Fuente | Qué aporta | Acceso | Notas |
|---|---|---|---|
| Catastro de Relaves 2025, Sernageomin (FeatureServer GeoIDE MINVU) | 839 depósitos: empresa, estado, tipo, método constructivo, tonelaje y volumen, comuna, coordenadas | API REST ArcGIS, `outSR=4326`, paginación de 2.000 | Nativo EPSG:3857; WGS84 huso 19S en los atributos. Ver `relaves.ingest.catastro` |
| WorldPop Chile 2025, 100 m (R2025A v1, constrained) | Población por píxel para contar habitantes en un radio | GeoTIFF, 62,5 MB. sha256 `2c4ab260…fec2953` | Raster EPSG:4326 |
| HydroRIVERS v10, Sudamérica | Red de cursos de agua con orden de Strahler y caudal medio | Shapefile en zip, 95,3 MB. sha256 `38bfdcdf…cc7d5` | El zip trae un PDF y la carpeta `HydroRIVERS_v10_sa_shp/`. Se recorta al bbox de Chile (133.094 tramos). No incluye quebradas pequeñas ni secas |
| USGS FDSN Event API | Sismos M6+ en Chile desde 1960 | GeoJSON, 435 eventos (incluye 1960 M9.5, 2010 M8.8) | Sin clave. Complemento: el índice usa NCh433, no el conteo de sismos |
| Cochilco, Anuario de Estadísticas 2000-2025 (xlsx) | Producción de cobre por faena y división | xlsx de 0,9 MB. sha256 `80d620da…c1b45` | Hoja `Tabla 2.3`, fila de encabezado con los años. Ver abajo |
| Zonificación sísmica NCh433 | Zona 1, 2 o 3 por comuna | Semilla manual `data/semillas/nch433_zonas_comuna.csv` (Task 4) | Pendiente |

## Cochilco: lectura de `Tabla 2.3`

- Unidad: miles de toneladas de cobre fino. El campo `unit` es `kt Cu fino`.
- La tabla mezcla empresas (por ejemplo `CODELCO`) y divisiones o faenas (por ejemplo `División El Teniente`) en la misma columna. `read_cochilco` no las separa: devuelve el nombre de la fila, sin la nota al pie `(n)`, tanto en `company` como en `mine`. La unión con el catastro se hace por nombre normalizado en dbt (Task 7).
- Se leen solo las filas hasta `TOTAL PRODUCCIÓN`. Las celdas vacías no generan fila.
- Cochilco no cubre oro ni minería pequeña, así que la tasa de match con el catastro será baja, sobre todo en depósitos abandonados.
