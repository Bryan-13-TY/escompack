# 🎨 Guía de estilos del frontend

Este documento explica qué tokens CSS existen y cómo usarlos al crear
pantallas o componentes nuevos.

## 1. Estructura

```
frontend/src/styles/
├── index.css           # punto de entrada, lo importa main.jsx
├── fonts.css           # fuentes tipográficas
├── base.css            # estilos de html, body, * y barras de scroll
└── tokens/
    ├── colors.css      # paleta y roles de color
    ├── layout.css      # espaciado, radios, bordes, sombras y efectos
    └── typography.css  # fuente y tamaños de texto
```

Los tokens son globales: se usan con `var(--nombre)` en cualquier
archivo CSS, sin importar nada.

## 2. Reglas

1. **Busca primero un token.** Escribe el valor directo solo si ninguno
   encaja y lo usa un único componente.
2. **Elige por función, no por apariencia.** El borde de una tarjeta es
   `--border-top-card`, aunque otro token se vea parecido.
3. **No uses la paleta en los componentes.** `--navy-*`, `--blue-*`, `--gray-*` y `--white` solo
   sirven para definir los roles en `colors.css`.
4. **Crea un token nuevo** cuando el valor se repita en dos o más
   componentes. Nómbralo por su uso y agrégalo a esta guía.

> ⚠️ Si escribes mal el nombre de un token, el navegador ignora la
> propiedad sin mostrar ningún error.

## 3. Colores

### Fondos
Van por capas: cada elemento usa un nivel más claro que el que lo contiene.

| Token | Úsalo para |
|---|---|
| `--color-bg-chrome` | Header, footer, y los extremos de un modal |
| `--color-bg-base` | Fondo de la vista |
| `--color-bg-surface` | Tarjetas, paneles y formularios |
| `--color-bg-elevated` | Elementos sobre un panel: inputs, filas de tabla |
| `--color-bg-highlight` | Hover o selección de lo anterior |
| `--color-overlay-soft` | Degradado sobre una imagen de fondo |
| `--color-overlay-modal` | Fondo oscuro detrás de un modal |
| `--color-overlay-header` | Fondo semitransparente del header flotante |

### Textos

| Token | Úsalo para |
|---|---|
| `--color-text-primary` | Texto normal y títulos |
| `--color-text-secondary` | Información de apoyo: rutas, fechas, contadores |
| `--color-text-muted` | Texto que no debe competir con el principal: nombres largos, etiquetas |
| `--color-text-strong` | Texto de un botón al hacer hover |
| `--color-accent` | Texto resaltado |

### Marca, acciones y bordes

| Token | Úsalo para |
|---|---|
| `--color-accent` | Botones, iconos, etiquetas y texto resaltado |
| `--color-accent-hover` | Fondo de un botón de marca al hacer hover |
| `--color-accent-border` | Borde de un elemento con fondo de marca |
| `--color-success`, `-border` | Iniciar o confirmar |
| `--color-danger`, `-border` | Detener, eliminar o mostrar errores |
| `--color-border` | Color de borde general |
| `--color-border-strong` | Borde sobre `--color-bg-highlight` |

## 4. Espaciado

Para `gap`, `padding` y `margin`.

| Token | Valor | Úsalo para |
|---|---|---|
| `--space-xs` | 5px | Icono y texto, interior de etiquetas |
| `--space-sm` | 8px | Label e input, opciones compactas |
| `--space-md` | 10px | Interior de botones e inputs, textos relacionados |
| `--space-lg` | 15px | Interior de tarjetas |
| `--space-xl` | 20px | Separación entre tarjetas o bloques |
| `--space-2xl` | 30px | Interior de formularios y paneles grandes |
| `--space-3xl` | 40px | Separación de secciones |
| `--padding-view-header` | 90px 30px | Encabezado de una vista |
| `--header-height` | 60px | Alto del header flotante |
| `--header-space` | 80px | Espacio que una vista deja libre arriba para el header |

Se pueden combinar: `padding: var(--space-md) var(--space-xl);`

## 5. Bordes, radios y efectos

| Token | Úsalo para |
|---|---|
| `--radius-md` | Radio por defecto (10px) |
| `--radius-sm` | Elemento dentro de otro con `--radius-md` (5px) |
| `--border-default` | Contorno de paneles, inputs y tablas |
| `--border-top-card` | Borde superior de tarjetas y paneles |
| `--border-top-control` | Borde superior de botones neutros |
| `--border-top-accent` | Borde superior de etiquetas con fondo de marca |
| `--shadow-card` | Sombra de tarjetas, paneles y menús flotantes |
| `--transform-pressed` | `transform` de un elemento en `:active` |

Para cambiar solo el color de un borde, por ejemplo al hacer hover, usa
`border-top-color: var(--color-accent);`.

## 6. Tipografía

La fuente de la aplicación es `--font-family-base`. Los `button` e
`input` no la heredan, hay que asignársela.

| Token | Valor | Úsalo para |
|---|---|---|
| `--font-size-sm` | 0.8rem | Etiquetas y datos secundarios |
| `--font-size-md` | 1rem | Texto normal |
| `--font-size-lg` | 1.2rem | Introducción de una sección |
| `--font-size-xl` | 1.5rem | Título de una tarjeta o modal |
| `--font-size-2xl` | 2rem | Título de una sección |
| `--font-size-3xl` | 2.5rem | Subtítulo de una vista |
| `--font-size-display` | de 3rem a 6rem | Título de una vista, se adapta al ancho |

## 7. Ejemplos

Las clases siguen BEM: `bloque__elemento--modificador`.

### Tarjeta

```css
.example-card {
    display: flex;
    flex-direction: column;
    gap: var(--space-xl);
    padding: var(--space-lg);
    border-top: var(--border-top-card);
    border-radius: var(--radius-md);

    font-family: var(--font-family-base);
    color: var(--color-text-primary);

    background-color: var(--color-bg-surface);
    box-shadow: var(--shadow-card);
}

.example-card:hover {
    background-color: var(--color-bg-elevated);
}

.example-card:active {
    transform: var(--transform-pressed);
}

.example-card__title {
    font-size: var(--font-size-xl);
    color: var(--color-accent);
}
```

### Etiqueta

```css
.example-card__badge {
    padding: var(--space-xs) var(--space-sm);
    border-top: var(--border-top-accent);
    border-radius: var(--radius-md);

    color: var(--color-text-primary);

    background-color: var(--color-accent);
}
```

### Encabezado de una vista con imagen

```css
.example-header {
    padding: var(--padding-view-header);

    background:
        linear-gradient(to top, var(--color-bg-base), var(--color-overlay-soft)),
        url('@assets/backgrounds/background-v8.jpg') center / cover no-repeat;
}

.example-header__title {
    font-size: var(--font-size-display);
}
```

Para botones usa el componente `Button`, que ya incluye estos estilos.
