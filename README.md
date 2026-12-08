# Path of Exile 2 — Notas del Parche 1.0 (Conquistadores de Wraeclast) en Castellano

Aplicación web interactiva para explorar las **132 páginas** de las notas del parche 1.0 de *Path of Exile 2* (*Conquistadores de Wraeclast*) traducidas al castellano de España, con **tooltips oficiales estilo PoE2DB** (`/sp/`), buscador bilingüe instantáneo y visor de los nuevos árboles de Ascendencia.

🌐 **Web en vivo:** https://poe2-notas.pages.dev/

## Características principales

- **Traducción completa y fiel a la mecánica de PoE2**: 71 secciones (13 capítulos) y 1.745 puntos/subpuntos con respeto estricto de modificadores (`aumentado` vs `más`, `reducido` vs `menos`), etiquetas oficiales (**523 Mejoras**, **307 Nerfs**, **400 Cambios**) y opción de cotejar el texto original en inglés en cada punto o de forma global.
- **1.219 tooltips interactivos estilo PoE2DB**: al pasar el ratón por cualquier objeto único, gema, habilidad, asistencia, ascendencia, pasiva o mecánica se muestra su ficha oficial en español (y al hacer clic se fija para explorar sus **758 palabras clave** anidadas).
- **Buscador instantáneo (`Ctrl+K` / `/`)**: busca tanto en español como en inglés (incluyendo nombres originales de entidades), resalta coincidencias exactas y permite saltar entre resultados.
- **Progreso de lectura y enlaces compartibles**: marca secciones leídas (persistido en `localStorage`) y copia enlaces directos a cualquier sección o punto concreto (`#s17`, `#s08_b042`).
- **Árboles de Ascendencia**: galería y visor ampliable para los árboles de *Knight*, *Assassin* e *Infiltrator*.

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

- Notas originales del parche 1.0 de *Path of Exile 2* propiedad de Grinding Gear Games (`source/poe2-1.0.pdf`).
- Datos y traducciones oficiales de entidades y palabras clave obtenidos de [PoE2DB (`/sp/`)](https://poe2db.tw/sp/).
