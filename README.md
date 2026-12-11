# Path of Exile 2 — Notas del Parche 1.0 (Conquistadores de Wraeclast) en Castellano

Aplicación web para explorar en castellano las **132 páginas** del parche 1.0 de *Path of Exile 2* (*Conquistadores de Wraeclast*) y las revisiones publicadas hasta el 11 de diciembre de 2026. Incluye fichas de PoE2DB (`/sp/`), buscador bilingüe y visor de árboles de ascendencia.

🌐 **Web en vivo:** https://poe2-notas.pages.dev/

## Características principales

- **Traducción completa y fiel a la mecánica de PoE2**: 101 secciones (13 capítulos) y 1.895 bloques con respeto estricto de modificadores (`aumentado` vs `más`, `reducido` vs `menos`), etiquetas (**571 Mejoras**, **317 Nerfs**, **492 Cambios**) y opción de cotejar el texto original en inglés en cada punto o de forma global.
- **1.247 tooltips interactivos estilo PoE2DB**: al pasar el ratón por cualquier objeto único, gema, habilidad, asistencia, ascendencia, pasiva o mecánica se muestra su ficha oficial en español (y al hacer clic se fija para explorar sus **758 palabras clave** anidadas).
- **Buscador instantáneo (`Ctrl+K` / `/`)**: busca tanto en español como en inglés (incluyendo nombres originales de entidades), resalta coincidencias exactas y permite saltar entre resultados.
- **Progreso de lectura y enlaces compartibles**: marca secciones leídas (persistido en `localStorage`) y copia enlaces directos a cualquier sección o punto concreto (`#s17`, `#s08_b042`).
- **Árboles de Ascendencia**: galería y visor ampliable para los árboles del Caballero (*The Knight*), Maestro de Armas (*The Master at Arms*), Asesino (*The Assassin*) e Infiltrador (*The Infiltrator*).

Las revisiones del 10 y 11 de diciembre se fechan según el horario de Nueva Zelanda (NZT). El capítulo de actualizaciones incluye los anuncios de GGG del 9 al 11 y enlaza las publicaciones. Las notas históricas revisadas incluyen un enlace al cambio posterior.

## Uso en local

```bash
npm install
npm run dev -- --open
```

En Windows también puedes hacer doble clic en `abrir-notas.bat`.

### Compilación

```bash
# Compilación local / Cloudflare Pages (/)
npm run build

# Despliegue directo en Cloudflare Pages
npx wrangler pages deploy dist --project-name=poe2-notas --branch=main

# Compilación para GitHub Pages (/poe2-patch-notes/)
GITHUB_PAGES=true npm run build
```

## Créditos

- [Notas oficiales actualizadas de GGG](https://pathofexile2.com/community/post/683), cotejadas con [PoE2DB](https://poe2db.tw/us/Version_1.0.0) y [PoE2 Dictionary](https://poe2dictionary.com/patch-notes/release/683/).
- Notas originales del parche 1.0 de *Path of Exile 2* propiedad de Grinding Gear Games (`source/poe2-1.0.pdf`).
- Datos y traducciones oficiales de entidades y palabras clave obtenidos de [PoE2DB (`/sp/`)](https://poe2db.tw/sp/).
