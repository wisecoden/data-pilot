import streamlit as st

from src.app import dashboard, data_chat

st.set_page_config(
    page_title="DataPilot",
    page_icon=":material/analytics:",
    layout="wide",
)

page = st.navigation(
    [
        st.Page(
            dashboard,
            title="Painel",
            icon=":material/space_dashboard:",
            default=True,
        ),
        st.Page(
            data_chat,
            title="Converse com os dados",
            icon=":material/forum:",
        ),
    ],
    position="sidebar",
)
page.run()
