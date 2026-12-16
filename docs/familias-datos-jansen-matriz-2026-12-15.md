# Familias de datos, paper de referencia y disponibilidad en Jansen

Ficha breve de la explicación del 15-12-2026, auditada contra el repositorio
oficial de la 3ª edición, la página del case study y la `ml4t-data 0.4.1`
instalada en el entorno del estudio factorial. Objetivo: decidir qué familia
sirve para qué en la cartera Darwinex Zero, sin confundir taxonomía,
metodología histórica y señal viva.

## Matriz operativa

| Familia | Paper / referencia | En Jansen | Uso para las 666 |
|---|---|---|---|
| Precios y volumen OHLCV | Jegadeesh-Titman (1993); Ang et al. (2006); Amihud (2002) | `ml4t-data`: Yahoo sin clave; Tiingo/EODHD con clave. Case studies diarios de acciones/ETF | **Señal viva**: momentum, reversión, vol. residual, beta, liquidez. Yahoo: sesgo de supervivencia y ajustes no auditables |
| Características de empresa precalculadas | Chen-Pelger-Zhu (2024, *Management Science*), 46 características, 1967-2016; Gu-Kelly-Xiu (2020) | Repo: case study *US Firm Characteristics*, mensual, ~2.500 acciones, 1996-2016, lag contable de 6 meses, identificadores anonimizados. Descarga gratuita: `uv run python data/download_all.py --free-only` (7 datasets, ~4 GB, casi todo este panel) | **Metodología y diccionario**, no señal viva: anónimo y termina en 2016 |
| Factores académicos agregados | Fama-French (2015); Carhart (1997); Frazzini-Pedersen (2014) BAB; Asness-Frazzini-Pedersen (2019) QMJ | `ml4t-data`: `FamaFrenchProvider` y `AQRFactorProvider`, sin clave | **Atribución y benchmark** de riesgo, no señal por acción |
| Taxonomía JKP: 153 factores, 13 temas | Jensen-Kelly-Pedersen (2023, *Journal of Finance*) | No hay proveedor ni dataset JKP en `ml4t-data` ni en el repo. Retornos por tema en jkpfactors.com; panel por acción vía WRDS | **Mapa y prior** bayesiano; sin WRDS no es fuente operable |
| Predictores OSAP: 209 señales por `permno` | Chen-Zimmermann (2022, *RFS*) | No está en Jansen; descarga en su página/Hugging Face | **Contraste de definiciones e IC histórico**; sin mapeo a ticker no construye la cartera actual |
| Fundamentales primarios y posicionamiento | Sloan (1996); Piotroski (2000); Lakonishok-Lee (2001) | Repo cap. 4: EDGAR/XBRL, Form 4, 13F, disciplina point-in-time. `ml4t-data` **no** tiene proveedor EDGAR | **Señal viva** de value, calidad, inversión y momentum fundamental, con código propio y regla filed+1 (ya hecho en el estudio) |
| Macro y regímenes | McCracken-Ng (FRED-MD); Welch-Goyal (2008) | `ml4t-data`: `FREDProvider` | Escalar exposición bruta/beta, no ordenar acciones. Ojo vintage: para backtest, ALFRED, no el dato revisado |
| Estimaciones, revisiones, sorpresas | Bernard-Thomas (1989); Chan-Jegadeesh-Lakonishok (1996) | Sin fuente gratuita fiable de I/B/E/S en repo ni en `ml4t-data` | Sustituto gratuito: SUE desde EDGAR + insiders, con decay probablemente más corto |
| Microestructura, opciones, texto | Tetlock (2007); Cremers-Weinbaum (2010) | Repo cap. 3 y case study NASDAQ-100 (ITCH); S&P 500 + opciones con datos licenciados; cap. 10 texto y cap. 22 RAG sobre filings | Secundarias hoy: datos de pago o vida media incompatible con rotación semanal con banda |
| Datos sintéticos | — | Repo cap. 5: TimeGAN, Tail-GAN, difusión | Robustez con historia corta; nunca evidencia de que un factor funciona |

## Dos precisiones tras auditar la respuesta oral

1. **46 frente a 57 características.** El paper CPZ y el capítulo 4 del repo
   hablan de **46** características rank-normalizadas. La página del case
   study *US Firm Characteristics* habla de **57** características
   «Chen-Pelger-Zhu» precalculadas. La discrepancia está en el propio
   material de Jansen: cita 46 para el paper y 57 solo para el panel del
   case study, sin dar por hecho que sean el mismo conjunto.
2. **FRED y la clave.** En la `ml4t-data 0.4.1` instalada,
   `FREDProvider(api_key=None, ..., anonymous=False)`: existe modo anónimo,
   así que «requiere clave» es demasiado fuerte. La clave gratuita sigue
   siendo lo recomendable por límites y estabilidad. Verificado por
   introspección local el 15-12-2026, junto con la lista de proveedores:
   no hay proveedor EDGAR, JKP ni OSAP; el de AQR se llama
   `AQRFactorProvider`.

## Regla de decisión para tu cartera

- **Vivo y operable hoy**: precios vía `ml4t-data` + fundamentales EDGAR con
  código propio. Es lo que ya usa el estudio de 6 factores.
- **Atribución**: Fama-French/AQR de `ml4t-data`.
- **Prior y taxonomía**: temas JKP.
- **Metodología ML histórica**: panel CPZ del repo (anónimo, hasta 2016).
- **Contraste externo**: OSAP.
- La confusión a evitar: que el repo traiga el panel de características no
  significa tener señal viva; sin identificadores ni datos posteriores a
  2016 no puede poblar la cartera de Darwinex Zero.

## Fuentes

- Repositorio oficial, 3ª edición: https://github.com/stefan-jansen/machine-learning-for-trading
- Case study US Firm Characteristics: https://www.ml4trading.io/case-studies/us-firm-characteristics/
- Capítulo 4, Fundamental and Alternative Data: https://www.ml4trading.io/third-edition/chapters/04_fundamental_alternative_data/
- Chen, Pelger y Zhu (2024), *Deep Learning in Asset Pricing*, Management Science 70(2), 714-750.
