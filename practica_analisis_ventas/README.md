# Ventas 2025 · Tablero ejecutivo

Tablero interactivo en Streamlit para presentar a la junta directiva los resultados de ventas 2025.

## Qué responde el tablero

| Pregunta de la junta | Dónde se ve |
|---|---|
| ¿Cuánto vendimos y cómo cerró el último mes? | Indicadores superiores |
| ¿De dónde viene el ingreso? ¿Qué tan concentrado está? | Respuestas clave · pestaña *Categorías y productos* |
| ¿Qué ciudades rinden más y qué venden? | Pestaña *Ciudades* |
| ¿Cómo va la tendencia? ¿Cuándo caímos y por qué? | Pestaña *Tendencia mensual* |
| ¿Hay ventas fuera de lo normal que revisar? | Pestaña *Ventas atípicas* (método IQR) |
| ¿Puedo ver o descargar el detalle? | Pestaña *Datos* |

Los filtros de la barra lateral (periodo, categorías y ciudades) actualizan todo el tablero.
Los textos de *Respuestas clave* se recalculan con cada filtro.

## Estructura del repositorio

```
├── app.py                  # Tablero Streamlit
├── ventas_limpias.csv      # Datos que usa el tablero
├── requirements.txt        # Dependencias que instala Streamlit Cloud
├── .streamlit/config.toml  # Tema visual
├── generar_datos.py        # 1. Genera ventas_2025.csv (datos simulados con errores)
├── limpieza.py             # 2. Limpia los datos -> ventas_limpias.csv
├── analisis.py             # 3. Análisis por consola + gráficos en reportes/
├── ventas_2025.csv         # Datos crudos
├── anomalias.csv           # Ventas atípicas (salida de analisis.py)
└── reportes/               # Gráficos PNG (salida de analisis.py)
```

## Ejecutar localmente

```bash
pip install -r requirements.txt
streamlit run app.py
```

Para regenerar los datos desde cero:

```bash
python generar_datos.py && python limpieza.py && python analisis.py
```

## Publicar en Streamlit Community Cloud

1. Sube este repositorio a GitHub (público o privado).
2. Entra a [share.streamlit.io](https://share.streamlit.io) con tu cuenta de GitHub.
3. Clic en **Create app**, luego elige el repositorio, la rama `main` y el archivo principal `app.py`.
4. Clic en **Deploy**. Streamlit instala lo que está en `requirements.txt` y publica la app.

## Notas metodológicas

- **Ingreso neto** = cantidad × precio unitario − costo de envío.
- **Margen**: como no se registra el costo del producto, el tablero muestra qué porcentaje de cada venta se va en envío.
- **Ventas atípicas**: una venta es atípica si su ingreso neto queda fuera de [Q1 − 1,5·IQR, Q3 + 1,5·IQR]. Por defecto se compara contra su propia categoría, para que un portátil no se marque como atípico solo por ser caro.
- Los datos son **simulados** con fines de práctica.
