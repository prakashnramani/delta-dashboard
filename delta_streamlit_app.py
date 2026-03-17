import streamlit as st
import pandas as pd
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import json
import time

# --- CONFIGURATION ---
st.set_page_config(page_title="Delta Options Analysis", layout="wide", initial_sidebar_state="expanded")

# IMPORTANT: You must create a new Google Sheet and share it with the service account email.
# Replace this with the ID of your new Google Sheet.
SPREADSHEET_ID = "1hiqA4ygi5HzrQAT_x-NGKstqqJUZphKqTv45B6rtzuU"

# Secrets handling for Streamlit Cloud
# When deployed, Streamlit uses st.secrets to store the service account JSON
@st.cache_resource
def init_connection():
    try:
        # Try local file first
        creds = ServiceAccountCredentials.from_json_keyfile_name(
            "service_account.json",
            ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
        )
    except Exception:
        # Fallback to Streamlit secrets (for cloud deployment)
        if "gcp_service_account" in st.secrets:
            creds_dict = dict(st.secrets["gcp_service_account"])
            creds = ServiceAccountCredentials.from_json_keyfile_dict(
                creds_dict,
                ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
            )
        else:
            st.error("No service account credentials found.")
            return None
    return gspread.authorize(creds)

client = init_connection()

@st.cache_data(ttl=60) # Cache data for 60 seconds to avoid hitting API limits too hard
def fetch_data():
    if not client: return []
    try:
        spreadsheet = client.open_by_key(SPREADSHEET_ID)
        sheet = spreadsheet.sheet1
        return sheet.get_all_values()
    except Exception as e:
        st.error(f"Error fetching data: {e}")
        return []

# --- UI LOGIC ---
st.title("📊 Delta Exchange Options Live Dashboard")

st.markdown("""
This dashboard automatically updates with data collected by your 24/7 cloud collector script.
""")

data = fetch_data()

if not data:
    st.warning("No data found in the Google Sheet. Make sure your `delta_cloud_collector.py` script is running and `SPREADSHEET_ID` is correctly configured.")
    st.stop()

# Auto-refresh mechanism
count = st_autorefresh = st.sidebar.slider("Auto-refresh interval (seconds)", min_value=10, max_value=300, value=60)
st.sidebar.text(f"Refreshing every {count}s.")
time.sleep(count)
st.rerun()

st.subheader("Raw Data Stream")
st.write(f"Total Rows: {len(data)}")

# Data representation logic
# Currently the collector appends horizontally. We can extract the latest block.
if len(data) > 0:
    # Find headers (row 2 typically)
    try:
        num_cols = len(data[0])
        st.write(f"Total Columns tracked: {num_cols}")
        
        # We find the *last* block appended horizontally.
        # The collector uses 7 columns per block + 1 empty space = 8 columns
        latest_block_start = max(0, num_cols - 7)
        
        latest_time = data[0][latest_block_start] if len(data[0]) > latest_block_start else "Unknown"
        st.info(f"Latest Snapshot: {latest_time}")
        
        # Display the table
        headers = data[1][latest_block_start:latest_block_start+7]
        rows = [r[latest_block_start:latest_block_start+7] for r in data[2:] if len(r) > latest_block_start]
        
        df = pd.DataFrame(rows, columns=headers)
        
        # Clean Data
        for col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='ignore')
            
        st.dataframe(df.style.highlight_max(axis=0), use_container_width=True)
        
    except Exception as e:
        st.error(f"Error parsing sheet data format: {e}")
        st.dataframe(data)
