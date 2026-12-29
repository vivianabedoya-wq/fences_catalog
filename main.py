import streamlit as st
import os
from dotenv import load_dotenv
from app.pages import catalog
from app.config.settings import APP_TITLE

load_dotenv()

ICON = os.getenv("FAVICON")
st.set_page_config(page_title=APP_TITLE, 
                   page_icon=ICON,
                   layout="wide")
catalog.view()
