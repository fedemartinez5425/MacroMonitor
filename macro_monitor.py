import streamlit as st
import pandas as pd
import requests
from datetime import datetime, timedelta
import plotly.graph_objects as go
import plotly.express as px
from google.oauth2.service_account import Credentials
import gspread
import urllib3

# Deshabilitar warnings SSL (solo para desarrollo local)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Configuración de página
st.set_page_config(
    page_title="Macro Monitor Argentina",
    page_icon="📊",
    layout="wide"
)

# Constantes - API Oficial BCRA
BCRA_API_BASE = "https://api.bcra.gob.ar"

# IDs de variables según documentación BCRA
VARIABLES_BCRA = {
    'reservas': 1,           # Reservas Internacionales
    'base_monetaria': 3,     # Base Monetaria
    'm2_privado': 35,        # M2 privado
    'badlar': 7,             # BADLAR
    'plazo_fijo': 8,         # Tasa pasiva 30-44 días
}

# ==================== GOOGLE SHEETS ====================
@st.cache_resource
def get_gsheets_client():
    """Conecta con Google Sheets usando credenciales de Streamlit secrets"""
    try:
        credentials = Credentials.from_service_account_info(
            st.secrets["gcp_service_account"],
            scopes=["https://www.googleapis.com/auth/spreadsheets"]
        )
        return gspread.authorize(credentials)
    except Exception as e:
        st.warning(f"Google Sheets no configurado (opcional): {e}")
        return None

def save_to_sheets(df, sheet_name):
    """Guarda datos en Google Sheets"""
    client = get_gsheets_client()
    if client:
        try:
            sheet = client.open("Macro Monitor Argentina").worksheet(sheet_name)
            sheet.clear()
            sheet.update([df.columns.values.tolist()] + df.values.tolist())
        except:
            st.info(f"Hoja '{sheet_name}' no existe. Créala en Google Sheets.")

def load_from_sheets(sheet_name):
    """Carga datos desde Google Sheets"""
    client = get_gsheets_client()
    if client:
        try:
            sheet = client.open("Macro Monitor Argentina").worksheet(sheet_name)
            data = sheet.get_all_records()
            return pd.DataFrame(data)
        except:
            return pd.DataFrame()
    return pd.DataFrame()

# ==================== BCRA API ====================
@st.cache_data(ttl=3600)
def fetch_bcra_variable(id_variable, dias=365):
    """Obtiene datos de variables monetarias del BCRA (API oficial)"""
    try:
        # Calcular fechas
        fecha_hasta = datetime.now().strftime('%Y-%m-%d')
        fecha_desde = (datetime.now() - timedelta(days=dias)).strftime('%Y-%m-%d')
        
        url = f"{BCRA_API_BASE}/estadisticas/v4.0/Monetarias/{id_variable}"
        params = {
            'desde': fecha_desde,
            'hasta': fecha_hasta
        }
        
        response = requests.get(url, params=params, timeout=15, verify=False)
        
        if response.status_code == 200:
            data = response.json()
            if data.get('status') == 200 and data.get('results'):
                detalle = data['results'][0].get('detalle', [])
                df = pd.DataFrame(detalle)
                if not df.empty:
                    df['fecha'] = pd.to_datetime(df['fecha'])
                    df = df.sort_values('fecha')
                    return df.set_index('fecha')
        
        return pd.DataFrame()
    except Exception as e:
        st.error(f"Error obteniendo variable {id_variable}: {e}")
        return pd.DataFrame()

@st.cache_data(ttl=3600)
def fetch_tipo_cambio(cod_moneda='USD', dias=365):
    """Obtiene cotizaciones de tipo de cambio del BCRA"""
    try:
        fecha_hasta = datetime.now().strftime('%Y-%m-%d')
        fecha_desde = (datetime.now() - timedelta(days=dias)).strftime('%Y-%m-%d')
        
        url = f"{BCRA_API_BASE}/estadisticascambiarias/v1.0/Cotizaciones/{cod_moneda}"
        params = {
            'fechaDesde': fecha_desde,
            'fechaHasta': fecha_hasta
        }
        
        response = requests.get(url, params=params, timeout=15, verify=False)
        
        if response.status_code == 200:
            data = response.json()
            if data.get('status') == 200 and data.get('results'):
                records = []
                for item in data['results']:
                    fecha = pd.to_datetime(item['fecha'])
                    # Buscar tipo de cambio de referencia (mayorista)
                    for detalle in item.get('detalle', []):
                        if detalle.get('tipoCotizacion') == 2:  # Tipo Vendedor
                            records.append({
                                'fecha': fecha,
                                'valor': detalle.get('tipoPase', 0)
                            })
                            break
                
                if records:
                    df = pd.DataFrame(records)
                    df = df.sort_values('fecha')
                    return df.set_index('fecha')
        
        return pd.DataFrame()
    except Exception as e:
        st.error(f"Error obteniendo tipo de cambio: {e}")
        return pd.DataFrame()

# ==================== CÁLCULOS ====================
def calcular_tasa_real_ex_ante(tasa_nominal, inflacion_esperada):
    """Tasa real ex ante = (1+i)/(1+π_e) - 1"""
    return ((1 + tasa_nominal) / (1 + inflacion_esperada)) - 1

def calcular_variacion_real_tc(tc_actual, tc_anterior, inflacion):
    """Variación real del tipo de cambio"""
    var_nominal = (tc_actual / tc_anterior - 1) if tc_anterior != 0 else 0
    return var_nominal - inflacion

def calcular_m2_real(m2_yoy, inflacion_yoy):
    """Crecimiento real de M2"""
    return m2_yoy - inflacion_yoy

def diagnostico_macro(tasa_real, var_real_tc, m2_real):
    """Diagnóstico automático de situación macro"""
    alertas = []
    
    if tasa_real < 0:
        alertas.append("⚠️ Tasa real negativa → Presión cambiaria potencial")
    elif tasa_real > 10:
        alertas.append("✅ Tasa real muy positiva → Ancla monetaria fuerte")
    
    if var_real_tc < -10:
        alertas.append("📉 Apreciación real significativa → Riesgo competitividad")
    elif var_real_tc > 10:
        alertas.append("📈 Depreciación real → Mejora competitiva")
    
    if m2_real > 15:
        alertas.append("🔴 Expansión monetaria real excesiva → Riesgo inflacionario")
    elif m2_real < -10:
        alertas.append("🟡 Contracción monetaria real fuerte")
    
    return alertas if alertas else ["✅ Indicadores en equilibrio relativo"]

# ==================== UI ====================
st.title("📊 Macro Monitor Argentina")
st.caption("Dashboard cuantitativo de variables macroeconómicas clave")

# Sidebar
with st.sidebar:
    st.header("⚙️ Configuración")
    dias_historico = st.slider("Días de histórico", 30, 730, 365)
    
    st.divider()
    st.subheader("Parámetros")
    inflacion_esperada = st.number_input("Inflación esperada anual (%)", 0.0, 500.0, 120.0) / 100
    
    if st.button("🔄 Actualizar datos"):
        st.cache_data.clear()
        st.rerun()

# Tabs principales
tab1, tab2, tab3, tab4 = st.tabs(["📈 Dashboard", "💱 Cambiario", "💰 Monetario", "📊 Diagnóstico"])

# ==================== TAB 1: DASHBOARD ====================
with tab1:
    col1, col2, col3 = st.columns(3)
    
    # Obtener datos clave
    usd = fetch_tipo_cambio('USD', dias_historico)
    reservas = fetch_bcra_variable(VARIABLES_BCRA['reservas'], dias_historico)
    base = fetch_bcra_variable(VARIABLES_BCRA['base_monetaria'], dias_historico)
    
    # Métricas principales
    with col1:
        if not usd.empty:
            tc_actual = usd['valor'].iloc[-1]
            tc_var = ((tc_actual / usd['valor'].iloc[-30] - 1) * 100) if len(usd) >= 30 else 0
            st.metric("USD Mayorista", f"${tc_actual:,.2f}", f"{tc_var:+.1f}% (30d)")
    
    with col2:
        if not reservas.empty:
            res_actual = reservas['valor'].iloc[-1]
            res_var = res_actual - reservas['valor'].iloc[-30] if len(reservas) >= 30 else 0
            st.metric("Reservas BCRA", f"USD {res_actual:,.0f}M", f"{res_var:+,.0f}M (30d)")
    
    with col3:
        if not base.empty:
            base_actual = base['valor'].iloc[-1]
            base_var = ((base_actual / base['valor'].iloc[-30] - 1) * 100) if len(base) >= 30 else 0
            st.metric("Base Monetaria", f"${base_actual:,.0f}M", f"{base_var:+.1f}% (30d)")
    
    # Gráfico tipo de cambio
    st.subheader("Evolución Tipo de Cambio")
    if not usd.empty:
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=usd.index, 
            y=usd['valor'],
            mode='lines',
            name='USD Mayorista',
            line=dict(color='#1f77b4', width=2)
        ))
        fig.update_layout(
            height=400,
            hovermode='x unified',
            xaxis_title="Fecha",
            yaxis_title="ARS/USD",
            template="plotly_white"
        )
        st.plotly_chart(fig, use_container_width=True)

# ==================== TAB 2: CAMBIARIO ====================
with tab2:
    st.subheader("Sector Cambiario")
    
    col1, col2 = st.columns(2)
    
    with col1:
        if not usd.empty:
            # Variación real del dólar
            if len(usd) >= 365:
                tc_12m = usd['valor'].iloc[-365]
                var_real = calcular_variacion_real_tc(tc_actual, tc_12m, inflacion_esperada)
                st.metric("Variación Real TC (12m)", f"{var_real*100:.1f}%")
            
            # Gráfico histórico
            fig = px.line(usd.reset_index(), x='fecha', y='valor', title='Tipo de Cambio Mayorista')
            fig.update_traces(line_color='#2ecc71')
            st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        if not reservas.empty:
            st.metric("Reservas Netas", f"USD {reservas['valor'].iloc[-1]:,.0f}M")
            
            # Gráfico reservas
            fig = px.area(reservas.reset_index(), x='fecha', y='valor', title='Reservas Internacionales')
            fig.update_traces(fillcolor='rgba(46, 204, 113, 0.3)', line_color='#27ae60')
            st.plotly_chart(fig, use_container_width=True)

# ==================== TAB 3: MONETARIO ====================
with tab3:
    st.subheader("Agregados Monetarios")
    
    m2 = fetch_bcra_variable(VARIABLES_BCRA['m2_privado'], dias_historico)
    badlar = fetch_bcra_variable(VARIABLES_BCRA['badlar'], dias_historico)
    
    col1, col2 = st.columns(2)
    
    with col1:
        if not base.empty:
            fig = px.line(base.reset_index(), x='fecha', y='valor', title='Base Monetaria')
            fig.update_traces(line_color='#e74c3c')
            st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        if not m2.empty:
            fig = px.line(m2.reset_index(), x='fecha', y='valor', title='M2 Privado')
            fig.update_traces(line_color='#9b59b6')
            st.plotly_chart(fig, use_container_width=True)
    
    # Tasas de interés
    if not badlar.empty:
        st.subheader("Tasas de Interés")
        tasa_nominal = badlar['valor'].iloc[-1] / 100
        tasa_real = calcular_tasa_real_ex_ante(tasa_nominal, inflacion_esperada)
        
        col1, col2 = st.columns(2)
        col1.metric("BADLAR", f"{tasa_nominal*100:.2f}%")
        col2.metric("Tasa Real Ex-Ante", f"{tasa_real*100:.1f}%")
        
        fig = px.line(badlar.reset_index(), x='fecha', y='valor', title='Evolución BADLAR')
        fig.update_traces(line_color='#f39c12')
        st.plotly_chart(fig, use_container_width=True)

# ==================== TAB 4: DIAGNÓSTICO ====================
with tab4:
    st.subheader("🧠 Diagnóstico Macro Automático")
    
    # Calcular métricas
    if not usd.empty and not badlar.empty:
        tasa_real = calcular_tasa_real_ex_ante(badlar['valor'].iloc[-1]/100, inflacion_esperada)
        
        if len(usd) >= 365:
            var_real_tc = calcular_variacion_real_tc(usd['valor'].iloc[-1], usd['valor'].iloc[-365], inflacion_esperada)
        else:
            var_real_tc = 0
        
        m2_real = 0  # Simplificado, necesitaría datos de inflación real
        
        # Mostrar métricas
        col1, col2, col3 = st.columns(3)
        col1.metric("Tasa Real Ex-Ante", f"{tasa_real*100:.1f}%")
        col2.metric("Var. Real TC (12m)", f"{var_real_tc*100:.1f}%")
        col3.metric("M2 Real (est.)", f"{m2_real:.1f}%")
        
        # Diagnóstico
        st.divider()
        alertas = diagnostico_macro(tasa_real*100, var_real_tc*100, m2_real)
        
        st.markdown("### 📋 Alertas y Diagnóstico")
        for alerta in alertas:
            st.info(alerta)
        
        # Guardar snapshot
        if st.button("💾 Guardar snapshot en Google Sheets"):
            snapshot = pd.DataFrame({
                'fecha': [datetime.now().strftime('%Y-%m-%d %H:%M')],
                'tc': [usd['valor'].iloc[-1] if not usd.empty else None],
                'reservas': [reservas['valor'].iloc[-1] if not reservas.empty else None],
                'base': [base['valor'].iloc[-1] if not base.empty else None],
                'tasa_real': [tasa_real*100],
                'var_real_tc': [var_real_tc*100]
            })
            save_to_sheets(snapshot, "snapshots")
            st.success("✅ Snapshot guardado")

# Footer
st.divider()
st.caption("🔬 Macro Monitor Argentina | Análisis cuantitativo automatizado")
st.caption("Datos: BCRA API | Actualización: tiempo real")
