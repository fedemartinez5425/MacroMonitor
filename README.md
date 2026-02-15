# 📊 Macro Monitor Argentina

Dashboard cuantitativo profesional para monitorear variables macroeconómicas de Argentina en tiempo real.

## 🎯 Características

- **Dashboard interactivo** con métricas clave (TC, reservas, base monetaria)
- **Cálculos automáticos**: tasas reales, variación real del dólar, M2 real
- **Diagnóstico automático** basado en reglas cuantitativas
- **Gráficos interactivos** con Plotly
- **Persistencia en Google Sheets** para snapshots históricos
- **Actualización en tiempo real** desde BCRA API

## 📦 Instalación

```bash
# Clonar o descargar los archivos
# Instalar dependencias
pip install -r requirements.txt

# Configurar secrets
mkdir -p .streamlit
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
# Editar .streamlit/secrets.toml con tus credenciales
```

## 🔑 Configuración

**NO necesitás token del BCRA** - la API es completamente pública y gratuita.

### Google Sheets (opcional)

Solo si querés guardar snapshots históricos:

1. Crear proyecto en Google Cloud Platform
2. Habilitar Google Sheets API
3. Crear Service Account y descargar JSON de credenciales
4. Copiar credenciales a `.streamlit/secrets.toml`
5. Crear spreadsheet "Macro Monitor Argentina" en Google Sheets
6. Compartir el spreadsheet con el email del service account
7. Crear hoja "snapshots" dentro del spreadsheet

**La app funciona perfectamente sin Google Sheets** - solo no guardará histórico.

## 🚀 Uso

```bash
streamlit run macro_monitor.py
```

La aplicación se abrirá en `http://localhost:8501`

## 📊 Variables monitoreadas

### Cambiario
- Tipo de cambio mayorista (USD/ARS)
- Reservas internacionales
- Variación real del tipo de cambio

### Monetario
- Base monetaria
- M2 privado
- BADLAR (tasa de referencia)

### Indicadores derivados
- Tasa real ex-ante
- Diagnóstico automático de situación macro
- Alertas de riesgo cambiario/inflacionario

## 🧠 Diagnóstico Automático

El sistema genera alertas basadas en:

- **Tasa real < 0%**: Presión cambiaria potencial
- **Variación real TC < -10%**: Apreciación real significativa
- **M2 real > 15%**: Riesgo inflacionario por expansión monetaria

## 🔧 Estructura del código

```python
# Fetch de datos BCRA
fetch_bcra(endpoint, days)

# Cálculos macro
calcular_tasa_real_ex_ante(tasa_nominal, inflacion_esperada)
calcular_variacion_real_tc(tc_actual, tc_anterior, inflacion)
calcular_m2_real(m2_yoy, inflacion_yoy)

# Diagnóstico
diagnostico_macro(tasa_real, var_real_tc, m2_real)
```

## 📈 Próximas mejoras sugeridas

- [ ] Integración con INDEC para inflación oficial
- [ ] Cálculo de TCRM (Tipo de Cambio Real Multilateral)
- [ ] Z-scores históricos para detectar extremos
- [ ] Modelo BEER simplificado
- [ ] Alertas por Telegram/Email
- [ ] Export a PDF de reportes

## ⚠️ Notas importantes

- **API oficial del BCRA** - gratuita, sin necesidad de token
- Endpoints:
  - Variables monetarias: `https://api.bcra.gob.ar/estadisticas/v4.0/Monetarias/{id}`
  - Tipo de cambio: `https://api.bcra.gob.ar/estadisticascambiarias/v1.0/Cotizaciones/USD`
- Google Sheets es **opcional** - solo para persistir snapshots
- Los cálculos asumen inflación esperada configurable
- Cache de 1 hora en datos para no saturar la API

## 📞 Soporte

Para mejoras o consultas sobre análisis macro cuantitativo aplicado.

---

**Disclaimer**: Esta herramienta es solo para análisis educativo/informativo. No constituye asesoramiento financiero.
