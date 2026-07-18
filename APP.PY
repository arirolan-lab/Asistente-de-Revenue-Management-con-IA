import pandas as pd
import os
import streamlit as st
from openai import OpenAI

# Configuración de la página visual
st.set_page_config(page_title="Revenue AI Assistant", layout="wide")
st.title("🤖 Asistente de Revenue Management con IA")

# 🔒 CONTROL DE SEGURIDAD PARA GITHUB:
# Busca la clave de forma segura en tu sistema local o en los Secrets de la nube
API_KEY = os.environ.get("OPENAI_API_KEY") or st.secrets.get("OPENAI_API_KEY", "")

if not API_KEY or API_KEY == "":
    st.error("❌ No se encontró la clave API de OpenAI. Por favor, configúrala en tu sistema o en los Secrets de Streamlit.")
    st.stop()

# Inicializamos el cliente oficial de OpenAI con la clave segura
client = OpenAI(api_key=API_KEY)

def limpiar_columna_numerica(df, columna):
    if columna in df.columns:
        df[columna] = df[columna].astype(str).str.replace('$', '', regex=False)
        df[columna] = df[columna].str.replace(',', '', regex=False).str.strip()
        df[columna] = pd.to_numeric(df[columna], errors='coerce').fillna(0)
    return df

# Carga y preparación interna de los datos
@st.cache_data
def cargar_datos(ruta_archivo):
    if not os.path.exists(ruta_archivo):
        return None
    if ruta_archivo.endswith('.xlsx') or ruta_archivo.endswith('.xls'):
        df = pd.read_excel(ruta_archivo, sheet_name='Sheet2')
    else:
        df = pd.read_csv(ruta_archivo)
    
    df = limpiar_columna_numerica(df, 'Rental Revenue')
    df = limpiar_columna_numerica(df, 'Rental Revenue STLY')
    df = limpiar_columna_numerica(df, 'Unit Goal+')
    return df

# 📂 RUTA RELATIVA: Cambiada para que funcione tanto en tu PC como en los servidores de GitHub/Streamlit
# Nota: Recuerda colocar el archivo "Analisis Abril - Copy.csv" en la misma carpeta que este script.
mi_ruta = "Analisis Abril - Copy.csv"
df_original = cargar_datos(mi_ruta)

if df_original is None:
    st.error(f"❌ No se encontró el archivo de datos ('{mi_ruta}') en la carpeta del proyecto. Por favor, asegúrate de subirlo a GitHub junto con el script.")
else:
    # --- BARRA LATERAL CONTROLES ---
    st.sidebar.header("Filtros de Análisis")
    
    # Selector de Mes
    meses_disponibles = df_original['Year & Month'].dropna().unique().tolist()
    mes_filtro = st.sidebar.selectbox("Selecciona el Mes:", meses_disponibles, index=meses_disponibles.index("2026-04 (Apr)") if "2026-04 (Apr)" in meses_disponibles else 0)
    
    # Filtrar por mes seleccionado
    df_mes = df_original[df_original['Year & Month'] == mes_filtro].copy()
    
    # Selector de Cliente Interactivo
    clientes_disponibles = sorted(df_mes['Client'].dropna().unique().tolist())
    cliente_seleccionado = st.sidebar.selectbox("Selecciona el Cliente/Propietario:", ["TODOS"] + clientes_disponibles)
    
    if cliente_seleccionado != "TODOS":
        df_filtrado = df_mes[df_mes['Client'] == cliente_seleccionado].copy()
    else:
        df_filtrado = df_mes.copy()
        
    st.sidebar.metric(label="Propiedades seleccionadas", value=len(df_filtrado))

    # --- VENTANA DE DIÁLOGO E INTERACCIÓN ---
    st.subheader(f"📊 Análisis de Datos para: {cliente_seleccionado} ({mes_filtro})")
    
    # Mostrar una vista previa de la tabla de datos en la interfaz
    st.dataframe(df_filtrado[['Listing Name', 'Client', 'Rental Revenue', 'Rental Revenue STLY', 'Unit Goal+']], width="stretch")
    
    st.markdown("---")
    st.write("💬 **Hazle preguntas a la IA sobre las propiedades filtradas de este cliente:**")

    # Cuadro de texto interactivo para que el usuario escriba su consulta
    consulta_usuario = st.text_input(
        "Escribe aquí (Ej: '¿Cuáles propiedades están más lejos de su meta y qué hago?' o 'Hazme un resumen ejecutivo para este cliente'):",
        key="query_input"
    )

    if st.button("Consultar a la IA") and consulta_usuario:
        with st.spinner("Pensando estrategia de revenue... 🧠"):
            
            # Construir un resumen compacto de las propiedades seleccionadas para pasárselo a OpenAI de fondo
            resumen_propiedades = ""
            for idx, row in df_filtrado.iterrows():
                if row['Unit Goal+'] == 0: continue
                pct = (row['Rental Revenue'] / row['Unit Goal+'] * 100)
                resumen_propiedades += f"- Propiedad: {row['Listing Name']} | Actual: ${row['Rental Revenue']:,.2f} | Meta: ${row['Unit Goal+']:,.2f} | Avance: {pct:.1f}% | STLY: ${row['Rental Revenue STLY']:,.2f}\n"
            
            # Contexto e instrucciones para OpenAI
            prompt_contexto = f"""
            Actúas como un Revenue Manager Senior. Tienes acceso a los siguientes datos reales del cliente actual filtrado:
            
            {resumen_propiedades}
            
            El usuario te ha hecho la siguiente pregunta específica sobre estos datos:
            "{consulta_usuario}"
            
            Por favor, responde detallada y profesionalmente basándote exclusivamente en estas métricas. Da sugerencias tácticas aplicables para herramientas de revenue (PriceLabs mínimos de noches, huecos/orphan gaps o tarifas base).
            """
            
            try:
                response = client.chat.completions.create(
                    model='gpt-4o',
                    messages=[
                        {"role": "system", "content": "Eres un consultor experto en Revenue Management para rentas vacacionales."},
                        {"role": "user", "content": prompt_contexto}
                    ],
                    temperature=0.7
                )
                
                # Mostrar respuesta en un cuadro visual bonito
                st.chat_message("assistant").write(response.choices[0].message.content)
                
            except Exception as e:
                st.error(f"❌ Error al conectar con OpenAI: {e}")