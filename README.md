# Listado de centros educativos de Canarias

Conjunto de datos abierto, versionado y actualizado automáticamente que parte del listado oficial de centros educativos del Gobierno de Canarias y lo enriquece con información que no está disponible, está incompleta o aparece separada en otros conjuntos de datos.

**Sitio web y documentación:** https://ateeducacion.github.io/listado-centros-educativos-canarias/

## Objetivo

El archivo [`centros.csv`](centros.csv), situado en la raíz del repositorio, reúne en un único recurso:

- los datos generales de los centros educativos publicados en el portal de datos abiertos de Canarias;
- el Centro del Profesorado (CEP) asociado, incluido su código;
- el Colectivo de Escuelas Rurales (CER), cuando corresponda;
- el Equipo de Orientación Educativa y Psicopedagógico (EOEP), cuando esté disponible;
- la zona de inspección educativa obtenida del conjunto de datos oficial de zonas de inspección;
- los CEP, CER, EOEP y oficinas Medusa como registros del mismo listado, identificados mediante su tipo de centro;
- los centros que publica el directorio operativo de la Consejería pero que todavía no aparecen en el conjunto de datos abiertos, principalmente las unidades de atención a personas adultas (UAPA).

Este repositorio es una solución temporal de enriquecimiento mientras las fuentes oficiales no incluyan todos estos datos de forma completa y coherente.

> Este proyecto no constituye una publicación oficial ni sustituye a los conjuntos de datos del Gobierno de Canarias. Cada dato conserva su procedencia y el proceso de transformación es reproducible.

## Archivo principal

```text
centros.csv
```

Los códigos de centro se tratan siempre como texto para conservar los ocho dígitos. El archivo se publica en UTF-8 y usa coma como separador.

Entre las columnas añadidas o normalizadas se encuentran:

| Columna | Descripción |
|---|---|
| `CentroProfesoresCodigo` | Código del CEP asociado. |
| `CentroProfesoresNombre` | Denominación normalizada del CEP. |
| `URLWebCEP` | Sitio web del CEP, cuando está disponible. |
| `CentroCER` | CER asociado, cuando corresponde. |
| `EOEP` | EOEP publicado o recuperado de las fuentes de apoyo. |
| `ZonaInspeccionCodigo` | Código de la zona de inspección. |
| `ZonaInspeccionNombre` | Denominación de la zona de inspección. |
| `FuenteCEP` | Procedencia de la asignación del CEP. |
| `FuenteZonaInspeccion` | Procedencia de la zona de inspección. |
| `Activo` | `1` si el centro está vigente y `0` si se conserva solo por trazabilidad histórica. |
| `FechaAlta` / `FechaBaja` | Vigencia conocida cuando una fuente oficial permite determinarla. |
| `CodigoSustituidoPor` | Código del centro que sustituye a uno dado de baja. |
| `FuenteCentro` | Procedencia del registro base: `Datos Abiertos de Canarias`, `data/additional_centres.csv` o `Directorio operativo de centros educativos`. |
| `CamposCorregidos` | Campos cuyo valor procede de una corrección revisada en `data/centre_field_overrides.csv` y no de la fuente original. |
| `FuenteEstado` / `FuenteEstadoURL` | Fuente pública usada para una corrección de vigencia. |
| `DenominacionesAnteriores` | Nombres que tuvo antes el centro, del más reciente al más antiguo y separados por ` \| `, según `data/centre_name_history.csv`. Vacía si no hay ningún cambio documentado. |

No se publica el nombre de la persona inspectora. Solo se incorpora la identificación de la zona de inspección.

## Fuentes

La generación consulta, como mínimo, los siguientes conjuntos de datos:

1. **Centros Educativos de Canarias**, publicado en el portal de datos abiertos del Gobierno de Canarias.
2. **Zonas de Inspección Educativa de Canarias**, del que se utilizan la relación entre centros y zonas y el catálogo de zonas.
3. Datos de apoyo mantenidos en este repositorio para completar las asignaciones de CEP que todavía no ofrece la fuente principal. Las webs públicas de los CEP se contrastan con el directorio oficial de Centros del Profesorado del Gobierno de Canarias.
4. Correcciones revisadas y versionadas cuando el BOC o el directorio oficial de centros se adelantan a la publicación de OpenData: de vigencia en `data/centre_overrides.csv` y de campos concretos en `data/centre_field_overrides.csv`.
5. **Directorio operativo de centros educativos**, el buscador público de la Consejería. Se usa para detectar diferencias respecto al catálogo versionado y para incorporar los centros que todavía no publica OpenData.
6. **Órdenes de denominación publicadas en el BOC**, de las que procede el historial de nombres de `data/centre_name_history.csv`.

El BOC se usa como detector de cambios. El workflow propone correcciones de denominación cuando una orden autoriza expresamente el nuevo nombre de un único centro y este coincide con el directorio operativo. Las correcciones se guardan con su procedencia en `data/centre_field_overrides.csv`, se regenera el catálogo y se incluye todo en el mismo PR para revisión. Si el directorio todavía publica el nombre antiguo, o si no se puede identificar el nombre concedido o el código que cita la orden no existe, la orden queda en `data/boc-pendiente.md` (`boc_name_not_applied`) y abre igualmente un PR para revisarla a mano; deja de avisar cuando el catálogo recoge el nombre nuevo y la orden figura en `data/centre_name_history.csv`. Las altas, bajas, discrepancias ambiguas y correcciones que ya tengan un override quedan pendientes de revisión manual. Sin `--propose-renames`, la vigilancia solo informa. La dirección de cada anuncio se construye a partir del identificador `BOC-A-…` del feed, porque el enlace que publica el RSS ya no se sirve; las publicaciones que no puedan leerse se cuentan en el informe en lugar de interrumpirlo.

El buscador responde a una consulta sin filtros con el listado completo del directorio. Con dos peticiones se obtiene el censo operativo entero —denominación, municipio, dirección, teléfono, correo, coordenadas y etapa— y la ficha por código añade el resto de campos publicados:

```text
.../.content/widgets-buscador-centros-openlayers/get-todos-centros.jsp
.../.content/widgets-buscador-centros-openlayers/get-centros.jsp
.../.content/widgets-buscador-centros-openlayers/get-centro-detalle.jsp?codigo=XXXXXXXX
```

La página `resultados/detalle` ya no incluye los datos en el HTML servido: los carga el navegador, de modo que leer esa página desde un cliente sin JavaScript devuelve fichas vacías. Estos widgets son la parte pública de la misma aplicación y **no son un contrato estable**: pueden cambiar, y por eso la comparación registra sus errores en lugar de modificar datos de forma automática. El CKAN DataStore interno que usa el buscador sigue sin utilizarse.

La automatización localiza los recursos OpenData mediante la API CKAN del portal, evitando depender permanentemente de identificadores de recurso concretos.

## Generación

```sh
python -m pip install -r requirements.txt
python scripts/update_data.py
python scripts/validate_data.py
python scripts/export_consumers.py
python scripts/check_boc.py

# Auditoría manual del directorio operativo, solo cuando se quiera revisar:
python scripts/directory_diff.py --scope candidates --workers 1 --delay 1
python scripts/directory_diff.py --scope all --workers 1 --delay 1

# Regenerar los centros que solo publica el directorio operativo:
python scripts/import_directory_centres.py --workers 1 --delay 1

# Convertir en correcciones las diferencias del último informe, campo a campo:
python scripts/apply_directory_fields.py --fields Telefono,CorreoElectronico
```

El proceso realiza estas operaciones:

1. descarga los recursos oficiales actuales;
2. normaliza códigos, encabezados y valores;
3. cruza cada centro con su zona de inspección mediante el código oficial;
4. completa los datos de CEP con la tabla curada;
5. conserva los datos de EOEP y CER disponibles;
6. incorpora los servicios educativos y los centros del directorio operativo que deban formar parte del listado único;
7. aplica únicamente correcciones revisadas y con fuente pública, de vigencia y de campos concretos;
8. añade a cada centro sus denominaciones anteriores documentadas;
9. genera `centros.csv` y `centros.json`;
10. valida códigos, duplicados, sustituciones, relaciones y estructura;
11. genera contratos reducidos para otros aplicativos;
12. comprueba publicaciones recientes del BOC; el workflow propone cambios de nombre verificados y regenera el catálogo antes de validar y abrir el PR.

La comparación exhaustiva con el directorio operativo se mantiene como una herramienta manual mediante `scripts/directory_diff.py`. No forma parte del CI ni de los workflows programados.

## Actualización automática

El workflow nocturno consulta las fuentes oficiales. Cuando detecta cambios:

- regenera los archivos;
- ejecuta las validaciones;
- ejecuta la vigilancia BOC;
- crea una rama automática;
- abre o actualiza un pull request con el resumen de altas, bajas y modificaciones.

La auditoría amplia del directorio operativo **no se ejecuta automáticamente**. Se lanza manualmente cuando se necesita contrastar el catálogo y puede configurarse con un único worker, pausas entre peticiones y lotes limitados. De este modo el repositorio no convierte GitHub Actions en un crawler periódico contra un servicio público ajeno.

Los cambios no se incorporan directamente a `main`: deben revisarse y fusionarse mediante pull request. La ausencia de un código en el directorio **no marca un centro como inactivo automáticamente**; una baja requiere una fuente explícita y revisable.

## Correcciones por campo

Cuando una fuente publica un valor equivocado y otra fuente pública permite comprobarlo, la corrección se versiona en `data/centre_field_overrides.csv`:

```text
Codigo,Campo,Valor,Fuente,FuenteURL
```

Cada fila sustituye un único valor y exige procedencia. El mecanismo es deliberadamente simple: no deduce campos dependientes, de modo que corregir la zona de inspección exige también las filas de su denominación y su fuente. El archivo no puede tocar los campos de vigencia (`Activo`, `FechaAlta`, `FechaBaja`, `CodigoSustituidoPor`, `FuenteEstado`, `FuenteEstadoURL`), que pertenecen a `data/centre_overrides.csv`, y la generación falla si una fila nombra una columna inexistente o si la corrección no llega al catálogo.

La columna `CamposCorregidos` enumera, en cada registro, los campos que proceden de una corrección, para que un consumidor pueda distinguirlos del valor original.

`scripts/apply_directory_fields.py` convierte en filas de este archivo las diferencias del último informe de `directory_diff.py`, pero solo para los campos que se le indiquen de forma explícita: ninguna diferencia se incorpora sola.

## Denominaciones anteriores

Los cambios de nombre de un centro se versionan en `data/centre_name_history.csv`, con una fila por cambio:

```text
Codigo,DenominacionAnterior,DenominacionNueva,Fecha,Fuente,FuenteURL,Nota
```

`Fecha` es la de la orden que autoriza el cambio. A partir de esta tabla, la columna `DenominacionesAnteriores` reúne los nombres que tuvo antes cada centro, del más reciente al más antiguo:

```text
35001475  CEE GUINIGUADA  →  CEE ROMÁN PÉREZ DÉNIZ | CEE SALVADOR RUEDA
```

Un nombre que el centro recuperó más tarde sigue apareciendo en su lugar de la secuencia. Cuando un centro cambia de código, el nombre antiguo no está aquí sino en el registro dado de baja, enlazado con `CodigoSustituidoPor`.

Criterios de la tabla:

- **Alcance.** Órdenes de la Consejería publicadas en el BOC entre 2002 y 2026 que conceden o cambian la denominación específica de un centro presente en el catálogo. Los cambios anteriores a 2002 todavía no están incorporados.
- **Solo el nombre propio.** Un cambio que afecta únicamente al tipo de centro (por ejemplo, de CEO a CEIP) no genera fila. Cada denominación se escribe como en el catálogo: las siglas del tipo que tenía el centro según la orden y el nombre en mayúsculas.
- **Centros sin denominación específica.** Cuando la orden concede su primer nombre a un centro, la denominación anterior es la provisional con la que figuraba: la del directorio de centros publicado en el BOC n.º 88, de 28.6.2002, si ya existía entonces, o `<SIGLAS> EN <lugar>`, que es la forma que usa el propio catálogo. No se registran los casos en que el nombre concedido coincide con la localidad con la que ya se identificaba el centro (de «CEO en Arona» a «CEO Arona»).
- **Erratas del BOC.** Algunas órdenes citan mal el código del centro, o no lo citan, y otras se corrigen después. `Nota` explica cada caso en que el centro o el nombre no salen literalmente de la orden citada.

La generación falla si una fila no tiene código, fecha, nombres o procedencia, si un nombre contiene el separador o si un centro tiene dos cambios con la misma fecha, y `validate_artifacts.py` comprueba que la columna del catálogo coincide con la tabla.

Cuando el BOC publique un nuevo cambio de denominación hay que añadir su fila a esta tabla a mano. La corrección de `Denominacion` en `data/centre_field_overrides.csv`, necesaria mientras OpenData no publique el nombre nuevo, la propone el workflow cuando puede verificarla, pero esa propuesta no escribe el historial.

## Contratos para otros aplicativos

GitHub Pages publica, además del conjunto completo:

- `centros.min.json`: catálogo ligero con código, denominación, isla, municipio, tipo, código del CEP asociado, código del EOEP de zona y estado; pensado para formularios y aplicaciones web. El CEP y el EOEP van como código (`cep`, `eoep`) y no como nombre, porque el nombre puede cambiar y el código, no; los dos son a su vez centros del catálogo, y ahí está su nombre.
- `centros-distancias.csv`: únicamente centros activos con coordenadas válidas, con el esquema que necesita el proyecto de distancias.
- `manifest.json`: versión de esquema, recuentos y, para **cada fichero publicado**
  (`centros.csv`, `centros.json`, `centros.min.json` y `centros-distancias.csv`),
  su SHA-256, su tamaño en bytes y su número de registros. Un consumidor puede así
  comprobar la descarga del conjunto completo, no solo la de los derivados.

Los consumidores deben usar estos contratos en lugar de volver a consultar directamente las fuentes upstream.

## Sitio web

El sitio de GitHub Pages (`docs/`) es un buscador de centros: se filtra por nombre, código, municipio, isla y tipo de centro, en lista o en mapa, y cada centro tiene su ficha en `?centro=<código>` (por ejemplo, `?centro=35002911`). La ficha enlaza con la [calculadora de distancias](https://ateeducacion.github.io/distancias_centros_educativos_canarias/) mediante `?origin=<código>`, y la calculadora enlaza de vuelta con la ficha.

La página `como-funciona/` explica de dónde salen los datos, cómo se actualizan, qué pasa con los centros cerrados y con los nombres anteriores, y cómo avisar de un error. La página `desarrolladores/` reúne los archivos publicados con su tamaño y su número de registros (leídos de `manifest.json`), explica el manifiesto y los campos más usados, e incluye ejemplos de uso. Comparte estilos con el sitio de distancias para que los dos se vean iguales.

## Limitaciones

- Las asignaciones de CEP procedentes de datos de apoyo pueden quedar desactualizadas si se modifica el ámbito territorial de un CEP.
- Algunos centros pueden no tener zona de inspección en el conjunto oficial.
- La ausencia de un valor no implica necesariamente que el servicio no exista; puede indicar que la fuente no lo publica.
- Las transformaciones automáticas no corrigen silenciosamente conflictos: se registran como errores o advertencias para su revisión, y cualquier corrección aplicada queda nombrada en `CamposCorregidos` con su fuente.
- La consulta sin filtros del buscador lista todos los códigos publicados, de modo que los centros ausentes del catálogo se detectan sin necesidad de otra fuente. Aun así, depende de una aplicación ajena que puede cambiar sin aviso.
- Los centros incorporados desde el directorio operativo no tienen zona de inspección en el conjunto oficial; solo se conserva la que publica su propia ficha, cuando existe.
- La presencia o ausencia de una ficha en el directorio operativo no se considera una señal suficiente para activar o desactivar un centro.
- `DenominacionesAnteriores` no es exhaustiva: solo recoge los cambios de nombre localizados en órdenes del BOC de 2002 a 2026. Que esté vacía no implica que el centro no haya tenido otro nombre.

## Cita

La forma recomendada de citar el conjunto de datos es:

> Área de Tecnología Educativa. *Listado de centros educativos de Canarias*. Conjunto de datos derivado y enriquecido a partir de fuentes del Gobierno de Canarias. https://github.com/ateeducacion/listado-centros-educativos-canarias

También se incluye el archivo [`CITATION.cff`](CITATION.cff), compatible con la función **Cite this repository** de GitHub.

## Licencia y atribución

El repositorio se distribuye bajo **Creative Commons Attribution 4.0 International (CC BY 4.0)**. El texto de la licencia está en [`LICENSE`](LICENSE).

La elección de CC BY 4.0 permite reutilizar la base de datos, la documentación y las transformaciones, pero obliga a conservar la atribución y a indicar los cambios. Esto es adecuado para un conjunto derivado de fuentes públicas que también requieren reconocimiento de procedencia.

Atribución de las fuentes:

> Información elaborada utilizando, entre otras, la obtenida del Gobierno de Canarias. Los datos han sido transformados y enriquecidos; esta publicación no es oficial ni implica respaldo del Gobierno de Canarias.

Al reutilizar los datos debe conservarse también la referencia al conjunto oficial de origen y la fecha de la versión utilizada.