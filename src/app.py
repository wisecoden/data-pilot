from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from src.llm import ask_openrouter
from src.metrics import calculate_kpis, monthly_revenue
from src.pipeline import DEFAULT_CLEAN_PATH, run_pipeline


def format_brl(value: Decimal | float | int) -> str:
    """Formata valores monetários no padrão brasileiro (R$ 1.234,56)."""
    formatted = f"{value:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"R$ {formatted}"


@st.cache_data
def load_data(clean_path: Path = DEFAULT_CLEAN_PATH) -> pd.DataFrame:
    """Carrega a base limpa, executando o pipeline caso o arquivo ainda não exista."""
    if not clean_path.is_file():
        run_pipeline(clean_output_path=clean_path)
    return pd.read_csv(clean_path, sep=";", decimal=",")


def dashboard() -> None:
    df = load_data()

    with st.sidebar:
        st.subheader(":material/tune: Controle")
        st.caption("Filtre a visualização")
        categories = st.pills(
            "Categorias",
            sorted(df["categoria"].dropna().unique()),
            selection_mode="multi",
            width="stretch",
            key="categories",
        )

    filtered_df = df[df["categoria"].isin(categories)] if categories else df
    kpis = calculate_kpis(filtered_df)
    data = monthly_revenue(filtered_df)

    with st.container(
        horizontal=True,
        horizontal_alignment="distribute",
        vertical_alignment="center",
    ):
        with st.container(gap="xxsmall"):
            st.title(":material/space_dashboard: :violet[Datapilot]", anchor=False)
            st.caption("Visão consolidada das vendas por categorias e período.")
        st.badge("painel de vendas", icon=":material/space_dashboard:", color="violet")

    st.space("small")

    revenue_panel, secondary_panel = st.columns([1.65, 1])
    revenue_panel.metric(
        ":violet-badge[:material/paid: Receita total]",
        format_brl(kpis["total_revenue"]),
        border=True,
        height=280,
        chart_data=data["receita"].tolist(),
        chart_type="area",
        delta_color="violet",
    )
    with secondary_panel:
        st.metric(
            ":blue-badge[:material/receipt_long: Pedidos]",
            kpis["total_orders"],
            border=True,
            height=132,
        )
        st.metric(
            ":green-badge[:material/analytics: Ticket médio]",
            format_brl(kpis["average_ticket_value"]),
            border=True,
            height=132,
        )

    items_col, clients_col, cancel_col = st.columns(3)
    items_col.metric(
        ":orange-badge[:material/inventory_2: Itens vendidos]",
        kpis["products_sold"],
        border=True,
    )
    clients_col.metric(
        ":blue-badge[:material/group: Clientes únicos]",
        kpis["unique_clients"],
        border=True,
    )
    cancel_rate_fmt = f"{kpis['cancellation_rate']:.2f}".replace(".", ",") + "%"
    cancel_col.metric(
        ":red-badge[:material/cancel: Taxa de cancelamento]",
        cancel_rate_fmt,
        border=True,
    )

    st.space("small")

    fig = px.line(data, x="mes", y="receita", markers=True)
    fig.update_traces(
        line={"color": "#cba6f7", "width": 3},
        marker={"color": "#b4befe", "size": 7},
        fill="tozeroy",
        fillcolor="rgba(203, 166, 247, 0.08)",
    )
    fig.update_layout(
        height=380,
        margin={"l": 20, "r": 20, "t": 20, "b": 16},
        hovermode="x unified",
        xaxis_title=None,
        yaxis_title=None,
    )
    fig.update_yaxes(tickprefix="R$ ", tickformat="~s")

    with st.container(border=True):
        with st.container(
            horizontal=True,
            horizontal_alignment="distribute",
            vertical_alignment="center",
        ):
            st.subheader(":material/show_chart: Receita por mês")
            st.badge("Mensal", color="blue")
        st.plotly_chart(
            fig,
            width="stretch",
            config={"displayModeBar": False, "scrollZoom": False},
        )


def data_chat() -> None:
    st.markdown(
        """
        <style>
        [data-testid="stChatMessage"] p { font-size: 1.15rem; line-height: 1.7; }
        [data-testid="stChatInput"] textarea { font-size: 1.1rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    messages: list[dict[str, str]] = st.session_state.setdefault(
        "data_chat_messages", []
    )

    with st.sidebar:
        st.subheader(":material/tune: Controle")
        if st.button(
            "Limpar conversa",
            icon=":material/delete_sweep:",
            width="stretch",
            disabled=not messages,
        ):
            st.session_state["data_chat_messages"] = []
            st.rerun()

    st.title(":material/forum: :violet[Converse com os dados]", anchor=False)
    st.caption("Pergunte sobre os indicadores calculados no painel.")

    for msg in messages:
        with st.chat_message(msg["role"], avatar=msg.get("avatar")):
            st.write(msg["content"])

    if question := st.chat_input(
        "Faça uma pergunta sobre os dados",
        submit_mode="disable",
    ):
        history = list(messages)
        messages.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.write(question)
        with st.chat_message("assistant", avatar=":material/robot_2:"):
            with st.spinner("Consultando os dados..."):
                answer = ask_openrouter(question, load_data(), history=history)
            st.write(answer)
        messages.append(
            {
                "role": "assistant",
                "content": answer,
                "avatar": ":material/robot_2:",
            }
        )
