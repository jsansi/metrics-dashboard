# metrics-dashboard

Panel de redes sociales de REACH para sus clientes (hoy, BTL Medical y BTL Estética en El Salvador). Se usa en
presentaciones con el cliente. Uso y vistas: `README.md`.

## Privacidad: este repo y su GitHub Pages son públicos

- Los datos del cliente viven solo en `interno/` y `metricas/`, excluidos en `.gitignore`. No los subas ni uses `git add -f`.
- No escribas cifras, hallazgos, competidores ni estrategia del cliente en archivos versionados: `index.html`, `scripts/`,
  `README.md`, este archivo o los mensajes de commit. Los textos con cifras van en `interno/datos/`.
- Antes de cada commit revisa `git status` y `git diff --cached`. Haz commit o push solo si Jaime lo pide.

## Archivos

- `index.html`: panel de BTL. HTML, CSS, JS y SVG en un solo archivo, sin dependencias. Es solo código.
- `importador.html`: herramienta anterior, multicliente, que lee CSV en el navegador.
- `scripts/build_btl_data.py`: genera `interno/datos/btl-metricas.js`. Ese archivo no se edita a mano.
- `interno/datos/btl-estrategia.js`: competencia, tendencias, oportunidades y plan. Se escribe a mano, con fuente y fecha.
- `interno/fuentes/metricool/*.json`: extracciones de Metricool, sin modificar.
- `interno/fuentes/nombres-temas.json`: nombres de clientes y especialistas que usa el script para clasificar temas.
- `BTL */metricas/`: CSV de Meta Business Suite, sin modificar.

## Reglas de cálculo

- No inventes, estimes ni rellenes datos. Si falta uno: «Dato no disponible». Un 0 en un campo que la fuente no reporta
  tampoco es un dato.
- Alcance y espectadores son personas únicas por día: se muestran como promedio diario y nunca se suman entre días.
- Facebook e Instagram nunca se suman entre sí.
- Un mes está completo solo si tiene todos sus días. Un mes parcial se compara por promedio diario o con los mismos días
  del otro mes, para que no parezca una caída.
- No calcules cambio porcentual si el valor anterior es 0.
- «Seguidores» del CSV son seguidores nuevos, no el total. En Instagram, el CSV omite los días sin seguidores nuevos.
- El CSV de Meta es la fuente principal. Metricool se muestra aparte; si no coinciden, muestra la diferencia, no las mezcles.
- Marca lo que es verificado, calculado o hipótesis. Tema y formato son correlaciones, no causas.

## Actualizar los datos

1. Jaime exporta los CSV de Meta y reemplaza los de `BTL */metricas/`, con los mismos nombres.
2. Extrae Metricool con las mismas columnas que ya tienen los JSON de `interno/fuentes/metricool/`.
3. En `scripts/build_btl_data.py` ajusta `TODAY` (fecha de extracción) y `DATA_END` (último día completo en todas las
   fuentes). `YEAR` es fijo: al cambiar de año hay que adaptar el script y el panel, no solo ese número.
4. Desde la raíz del repo: `python -I scripts/build_btl_data.py`. Debe imprimir `OK` y la ruta.
5. Abre `index.html`, revisa todas las pestañas y compara algunas cifras con los CSV. Busca también textos fijos en
   `index.html` que mencionen un mes concreto.

## Diseño

- Interfaz en español, visual y con poco texto: pestañas, tarjetas KPI y gráficos. Las explicaciones van en ⓘ y las tablas en
  secciones desplegables.
- Conserva los colores y variables que ya define `index.html`. Para revisar o pulir usa Impeccable, no Taste.
