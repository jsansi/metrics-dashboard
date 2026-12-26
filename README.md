# metrics-dashboard

## BTL El Salvador · plataforma de rendimiento y estrategia (`index.html`)

`index.html` es el panel estratégico de BTL Medical y BTL Estética (2026). Incluye
rendimiento mensual, comparación entre meses, contenido, audiencia, competencia en
El Salvador, tendencias, oportunidades y la estrategia de noviembre y diciembre.

El código es público, pero **los datos no**: el panel lee dos archivos de
`interno/datos/`, una carpeta excluida en `.gitignore`. En GitHub Pages el panel
muestra «Datos no cargados».

- `interno/datos/btl-metricas.js` — se genera con
  `python -I scripts/build_btl_data.py` a partir de los CSV de Meta Business Suite
  (`BTL */metricas/`, que no se modifican) y de las extracciones de Metricool
  guardadas tal cual en `interno/fuentes/metricool/`.
- `interno/datos/btl-estrategia.js` — investigación competitiva, tendencias,
  oportunidades y plan editorial, con la fuente y la fecha de cada dato.

Para actualizar: exporta los CSV nuevos, vuelve a extraer Metricool (mismas
columnas), ajusta `TODAY` y `DATA_END` en el script, ejecútalo y recarga la
página. La sección 11 del panel documenta las reglas de cálculo y las
discrepancias entre fuentes.

La herramienta anterior de importación de CSV (multicliente) sigue disponible en
`importador.html`. Lo que sigue describe esa herramienta.

A month-over-month performance dashboard for Facebook and Instagram, built from
the CSV exports in Meta Business Suite.

It is a single file, `importador.html`. It needs no server, build step or account,
and works on GitHub Pages or opened straight from your computer. Everything
runs in your browser: imported data is stored locally (IndexedDB) and never
uploaded.

## Clients and brands

The dashboard opens on the **Clients** page, in REACH colours. Each client
(for example BTL) holds one or more brands (BTL Medical, BTL Estética), and
each brand has its own data, exports folder and settings. Open a brand to see
its dashboards; they take the client's colours (BTL uses its corporate blues
and Noto Sans). Use **+ New client** and **Edit client** to add clients and set
their colours, and **+ Add brand** to add a brand.

## Using it

1. In Meta Business Suite, open **Insights** and export each Facebook and
   Instagram metric as a CSV. Save them in the brand's folder, with a
   `facebook` and an `instagram` folder inside, for example:

   ```
   BTL Medical/metricas/
     facebook/   Visualizaciones.csv, Espectadores.csv, …
     instagram/  Visualizaciones.csv, Alcance.csv, …
   ```

2. Open the brand in the dashboard and select **Connect folder…**, then choose
   that brand's `metricas` folder. This needs Chrome or Edge.
3. Choose two months in the bar at the top. Every view updates to compare them.

Each month, replace the CSVs in those folders with the new exports. The
dashboard reads the folder every time you open it; select **Refresh** in the top
bar if it is already open. After a browser restart, Chrome asks once for
permission to read the folder again (**Reconnect**).

Re-reading is safe: values are stored once per day, so overlapping dates are
updated rather than counted twice, and unchanged files are skipped. The CSVs
never leave your computer, even when the dashboard itself is on GitHub Pages.

In Safari or Firefox, drop the CSV files (or the two folders) on the page
instead.

## Views

- **Overview**: both platforms side by side, the biggest changes, and a
  12-month snapshot.
- **Facebook / Instagram**: one card per metric, then a detailed view of the
  selected metric (monthly history, day-by-day comparison, every month in a
  table).
- **Trends**: any metrics over 3, 6 or 12 months, all data or a custom range,
  by month or by day.
- **Data**: which months are complete, the list of imports (with Remove), and
  backup, restore and CSV export.

Switch between a client's brands with the brand button in the top bar.

## How the numbers are calculated

- Daily values are grouped into calendar months. A month with missing days is
  marked as incomplete. For a fair comparison with a partial month, switch to
  **Daily average**.
- Facebook **Viewers** and Instagram **Reach** are daily unique counts. Adding
  days together would count the same people more than once, so these always
  show as an average per day.
- **New follows** is the number of follows gained, not the total follower
  count. Instagram's export leaves out days with no new follows, so those days
  add nothing to the total.
- No percentage change is shown when the earlier month is 0. Facebook and
  Instagram figures are never added together.
- Colours show the direction of a change only. Set "Higher is better" or
  "Lower is better" per metric with the ⓘ button.

## Backups

Your data lives in this browser only. Use **Data → Download backup** in each brand to keep a
copy or to move to another computer, and **Restore from backup** to load it.
Clearing your browser's site data deletes anything that isn't backed up.

## Credits

Charts: charts-lib (from the chart-dashboard skill), inlined.
Typefaces: Inter, Sora and Noto Sans (Latin subsets), SIL Open Font License
1.1, embedded.
