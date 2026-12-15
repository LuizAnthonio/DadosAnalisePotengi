import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


st.set_page_config(
    page_title="Dashboard de Produtividade Médica",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    [data-testid="stImage"] img {
        border-radius: 12px;
        object-fit: cover;
        margin: 0 auto;
    }
    [data-testid="stMetric"] {
        background-color: #161B22;
        border: 1px solid #2A313C;
        padding: 16px 20px;
        border-radius: 12px;
    }
    [data-testid="stMetricLabel"] {
        font-size: 0.9rem;
        color: #9BA3AF;
    }
    [data-testid="stMetricValue"] {
        font-size: 1.8rem;
        font-weight: 700;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def limpar_numero(serie: pd.Series) -> pd.Series:
    return pd.to_numeric(
        serie.astype(str).str.strip().str.replace(",", ".", regex=False),
        errors="coerce",
    )


@st.cache_data
def carregar_dados() -> pd.DataFrame:
    arquivos = {
        "07-2026": "./data/JULHO.csv",
        "08-2026": "./data/AGOSTO.csv",
        "09-2026": "./data/SETEMBRO.csv",
        "10-2026": "./data/OUTUBRO.csv",
        "11-2026": "./data/NOVEMBRO.csv",
   
    }

    dfs = []
    for mes_ref, caminho in arquivos.items():
        try:
            temp = pd.read_csv(caminho)
            temp["mes"] = mes_ref
            dfs.append(temp)
        except FileNotFoundError:
            pass

    if not dfs:
        return pd.DataFrame()

    df = pd.concat(dfs, ignore_index=True)


    df["Profissional"] = (
        df["Profissional"].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
    )
    df["Especialidade"] = df["Especialidade"].astype(str).str.strip()


    df["Quantidade"] = limpar_numero(df["Quantidade"])
    df["Qtd Plantão"] = limpar_numero(df["Qtd Plantão"])
    df["Média de Atendimentos"] = limpar_numero(df["Média de Atendimentos"])


    df = df[(df["Quantidade"] > 0) & (df["Qtd Plantão"] > 0)].copy()


    df["Media_Real_Mes"] = df["Quantidade"] / df["Qtd Plantão"]


    df["data_ref"] = pd.to_datetime(df["mes"], format="%m-%Y")
    df = df.sort_values(["data_ref", "Profissional"]).reset_index(drop=True)

    return df


df = carregar_dados()

if df.empty:
    st.error("Nenhum arquivo CSV válido encontrado na pasta `./data/`.")
    st.stop()







st.sidebar.header("Filtros de Análise")


meses_ordenados = (
    df[["mes", "data_ref"]]
    .drop_duplicates()
    .sort_values("data_ref")["mes"]
    .tolist()
)
ultimos_6_meses = meses_ordenados[-6:]

meses_selecionados = st.sidebar.multiselect(
    "Meses de Referência",
    options=meses_ordenados,
    default=ultimos_6_meses,
    help="Por padrão traz os últimos 6 meses disponíveis na base.",
)

especialidades = sorted(df["Especialidade"].dropna().unique().tolist())
esp_selecionadas = st.sidebar.multiselect(
    "Especialidade",
    options=especialidades,
    default=especialidades,
)

min_plantoes = st.sidebar.slider(
    "Mínimo de plantões no período (para o Ranking)",
    min_value=0.5,
    max_value=20.0,
    value=2.0,
    step=0.5,
    help="Evita que médicos com apenas 0,5 ou 1 plantão distorçam o topo do ranking.",
)

criterio_ranking = st.sidebar.selectbox(
    "Ordenar Ranking por:",
    options=[
        "Média por Plantão (Ponderada)",
        "Total de Atendimentos",
        "Total de Plantões",
    ],
)

if not meses_selecionados or not esp_selecionadas:
    st.warning("Selecione pelo menos um mês e uma especialidade na barra lateral.")
    st.stop()

df_filtrado = df[
    (df["mes"].isin(meses_selecionados)) & (df["Especialidade"].isin(esp_selecionadas))
].copy()







st.title("UPA Potengi",text_alignment="center")
st.title("Atendimentos & Produtividade por Plantão",text_alignment="center")
st.caption(
    f"Período analisado: **{', '.join(meses_selecionados)}** • "
    f"Especialidades: **{', '.join(esp_selecionadas)}**"
,text_alignment="center")

total_atend = df_filtrado["Quantidade"].sum()
total_plantoes = df_filtrado["Qtd Plantão"].sum()
media_ponderada_geral = total_atend / total_plantoes if total_plantoes > 0 else 0
qtd_medicos = df_filtrado["Profissional"].nunique()


meses_ativos_ord = (
    df_filtrado[["mes", "data_ref"]]
    .drop_duplicates()
    .sort_values("data_ref")["mes"]
    .tolist()
)
delta_atend = None
delta_media = None

if len(meses_ativos_ord) >= 2:
    m_atual = meses_ativos_ord[-1]
    m_ant = meses_ativos_ord[-2]
    df_atual = df_filtrado[df_filtrado["mes"] == m_atual]
    df_ant = df_filtrado[df_filtrado["mes"] == m_ant]

    at_atual, at_ant = df_atual["Quantidade"].sum(), df_ant["Quantidade"].sum()
    med_atual = at_atual / df_atual["Qtd Plantão"].sum()
    med_ant = at_ant / df_ant["Qtd Plantão"].sum()

    delta_atend = f"{((at_atual - at_ant) / at_ant) * 100:+.1f}% ({m_atual} vs {m_ant})"
    delta_media = f"{med_atual - med_ant:+.1f} atend/plantão"

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total de Atendimentos", f"{int(total_atend):,}".replace(",", "."), delta_atend)
col2.metric("Total de Plantões", f"{total_plantoes:,.1f}".replace(".", ","))
col3.metric(
    "Média Geral por Plantão",
    f"{media_ponderada_geral:.1f}",
    delta_media,
)
col4.metric("Profissionais Ativos", f"{qtd_medicos}")

st.divider()




ranking_df = (
    df_filtrado.groupby(["Profissional", "Especialidade"], as_index=False)
    .agg(
        Total_Atendimentos=("Quantidade", "sum"),
        Total_Plantoes=("Qtd Plantão", "sum"),
        Meses_Ativos=("mes", "nunique"),
        Melhor_Mes_Media=("Media_Real_Mes", "max"),
    )
)


ranking_df["Media_Ponderada"] = (
    ranking_df["Total_Atendimentos"] / ranking_df["Total_Plantoes"]
)


bench_esp = (
    df_filtrado.groupby("Especialidade", as_index=False)
    .apply(
        lambda g: pd.Series(
            {"Media_Especialidade": g["Quantidade"].sum() / g["Qtd Plantão"].sum()}
        ),
        include_groups=False,
    )
)
ranking_df = ranking_df.merge(bench_esp, on="Especialidade", how="left")
ranking_df["Vs_Especialidade_%"] = (
    (ranking_df["Media_Ponderada"] - ranking_df["Media_Especialidade"])
    / ranking_df["Media_Especialidade"]
) * 100



ranking_elegivel = ranking_df[ranking_df["Total_Plantoes"] >= min_plantoes].copy()

mapa_ordenacao = {
    "Média por Plantão (Ponderada)": "Media_Ponderada",
    "Total de Atendimentos": "Total_Atendimentos",
    "Total de Plantões": "Total_Plantoes",
}
col_ordem = mapa_ordenacao[criterio_ranking]
ranking_elegivel = ranking_elegivel.sort_values(col_ordem, ascending=False).reset_index(
    drop=True
)
ranking_elegivel.insert(0, "Pos", [f"#{i+1}" for i in range(len(ranking_elegivel))])



aba_ranking, aba_evolucao, aba_medico = st.tabs(
    [
        "🏆Ranking (Últimos Meses)",
        "📈Evolução Mensal",
        "🩺Individual do Médico",
    ]
)



with aba_ranking:
    st.subheader(f"Ranking Consolidado ({len(meses_selecionados)} meses selecionados)")
    st.caption(
        f"Exibindo profissionais com **≥ {min_plantoes:.1f} plantões** no período "
        f"({len(ranking_elegivel)} de {len(ranking_df)} profissionais)."
    )

    if ranking_elegivel.empty:
        st.info("Nenhum médico atingiu o mínimo de plantões configurado no filtro lateral.")
    else:
        top_n = ranking_elegivel.head(15).iloc[::-1]  # Top 15 invertido para barra horizontal

        fig_rank = px.bar(
            top_n,
            x=col_ordem,
            y="Profissional",
            color="Especialidade",
            orientation="h",
            text=top_n[col_ordem].round(1),
            hover_data={
                "Total_Atendimentos": ":.0f",
                "Total_Plantoes": ":.1f",
                "Media_Ponderada": ":.1f",
                "Vs_Especialidade_%": ":+.1f%",
            },
            title=f"Top 15 Profissionais — {criterio_ranking}",
            template="plotly_dark",
            height=480,
        )
        fig_rank.update_traces(textposition="outside")
        fig_rank.update_layout(yaxis_title="", xaxis_title=criterio_ranking)
        st.plotly_chart(fig_rank, use_container_width=True)


        st.dataframe(
            ranking_elegivel[
                [
                    "Pos",
                    "Profissional",
                    "Especialidade",
                    "Meses_Ativos",
                    "Total_Plantoes",
                    "Total_Atendimentos",
                    "Media_Ponderada",
                    "Vs_Especialidade_%",
                ]
            ],
            use_container_width=True,
            hide_index=True,
            column_config={
                "Pos": st.column_config.TextColumn("Rank", width="small"),
                "Meses_Ativos": st.column_config.NumberColumn("Meses", format="%d"),
                "Total_Plantoes": st.column_config.NumberColumn("Plantões", format="%.1f"),
                "Total_Atendimentos": st.column_config.NumberColumn("Atendimentos", format="%d"),
                "Media_Ponderada": st.column_config.ProgressColumn(
                    "Média / Plantão",
                    format="%.1f",
                    min_value=0,
                    max_value=float(ranking_elegivel["Media_Ponderada"].max()),
                ),
                "Vs_Especialidade_%": st.column_config.NumberColumn(
                    "vs. Média Especialidade", format="%+.1f%%"
                ),
            },
        )


with aba_evolucao:
    evolucao = (
        df_filtrado.groupby(["mes", "data_ref", "Especialidade"], as_index=False)
        .agg(
            Atendimentos=("Quantidade", "sum"),
            Plantoes=("Qtd Plantão", "sum"),
        )
        .sort_values("data_ref")
    )
    evolucao["Media_Plantao"] = evolucao["Atendimentos"] / evolucao["Plantoes"]

    c_ev1, c_ev2 = st.columns(2)
    with c_ev1:
        fig_ev_media = px.line(
            evolucao,
            x="mes",
            y="Media_Plantao",
            color="Especialidade",
            markers=True,
            title="Evolução da Média de Atendimentos por Plantão",
            template="plotly_dark",
        )
        fig_ev_media.update_layout(xaxis_title="Mês", yaxis_title="Média / Plantão")
        st.plotly_chart(fig_ev_media, use_container_width=True)

    with c_ev2:
        fig_ev_vol = px.bar(
            evolucao,
            x="mes",
            y="Atendimentos",
            color="Especialidade",
            barmode="group",
            title="Volume Total de Atendimentos por Mês",
            template="plotly_dark",
        )
        fig_ev_vol.update_layout(xaxis_title="Mês", yaxis_title="Atendimentos")
        st.plotly_chart(fig_ev_vol, use_container_width=True)


    top_medicos_heat = (
        ranking_df.sort_values("Total_Atendimentos", ascending=False)
        .head(25)["Profissional"]
        .tolist()
    )
    heat_df = df_filtrado[df_filtrado["Profissional"].isin(top_medicos_heat)].pivot_table(
        index="Profissional",
        columns="mes",
        values="Media_Real_Mes",
        aggfunc="mean",
    )

  
    cols_crono = [m for m in meses_ativos_ord if m in heat_df.columns]
    heat_df = heat_df[cols_crono]

    fig_heat = px.imshow(
        heat_df,
        text_auto=".0f",
        aspect="auto",
        color_continuous_scale="Tealgrn",
        title="Mapa de Calor: Média por Plantão Mês a Mês (Top 25 em Volume)",
        template="plotly_dark",
        height=620,
    )
    fig_heat.update_layout(xaxis_title="Mês", yaxis_title="")
    st.plotly_chart(fig_heat, use_container_width=True)



with aba_medico:
    lista_medicos = sorted(df_filtrado["Profissional"].unique().tolist())
    medico_escolhido = st.selectbox("Selecione o Profissional:", lista_medicos)

    dados_med = (
        df_filtrado[df_filtrado["Profissional"] == medico_escolhido]
        .sort_values("data_ref")
        .copy()
    )
    esp_med = dados_med["Especialidade"].iloc[0]


    serie_esp = (
        df_filtrado[df_filtrado["Especialidade"] == esp_med]
        .groupby(["mes", "data_ref"], as_index=False)
        .apply(
            lambda g: pd.Series(
                {"Media_Especialidade": g["Quantidade"].sum() / g["Qtd Plantão"].sum()}
            ),
            include_groups=False,
        )
        .sort_values("data_ref")
    )
    dados_med = dados_med.merge(serie_esp, on=["mes", "data_ref"], how="left")

    m1, m2, m3, m4 = st.columns(4)
    tot_m_atend = dados_med["Quantidade"].sum()
    tot_m_plant = dados_med["Qtd Plantão"].sum()
    med_m_pond = tot_m_atend / tot_m_plant
    pos_geral = ranking_elegivel.loc[
        ranking_elegivel["Profissional"] == medico_escolhido, "Pos"
    ]
    rank_label = pos_geral.iloc[0] if not pos_geral.empty else "Fora do corte"

    m1.metric("Especialidade", esp_med)
    m2.metric("Atendimentos (Período)", f"{int(tot_m_atend)}")
    m3.metric("Plantões (Período)", f"{tot_m_plant:.1f}")
    m4.metric("Média Ponderada / Rank", f"{med_m_pond:.1f} ({rank_label})")

    fig_ind = go.Figure()
    fig_ind.add_trace(
        go.Bar(
            x=dados_med["mes"],
            y=dados_med["Quantidade"],
            name="Atendimentos no Mês",
            marker_color="rgba(59, 130, 246, 0.35)",
            yaxis="y2",
        )
    )
    fig_ind.add_trace(
        go.Scatter(
            x=dados_med["mes"],
            y=dados_med["Media_Real_Mes"],
            name=f"Média/Plantão — {medico_escolhido}",
            mode="lines+markers+text",
            text=dados_med["Media_Real_Mes"].round(1),
            textposition="top center",
            line=dict(color="#10B981", width=3),
        )
    )
    fig_ind.add_trace(
        go.Scatter(
            x=dados_med["mes"],
            y=dados_med["Media_Especialidade"],
            name=f"Média da Especialidade ({esp_med})",
            mode="lines+markers",
            line=dict(color="#F59E0B", width=2, dash="dash"),
        )
    )
    fig_ind.update_layout(
        title=f"Histórico Mensal — {medico_escolhido}",
        template="plotly_dark",
        yaxis=dict(title="Média por Plantão"),
        yaxis2=dict(title="Volume de Atendimentos", overlaying="y", side="right", showgrid=False),
        legend=dict(orientation="h", y=1.12),
    )
    st.plotly_chart(fig_ind, use_container_width=True)

    st.dataframe(
        dados_med[
            ["mes", "Quantidade", "Qtd Plantão", "Media_Real_Mes", "Media_Especialidade"]
        ].rename(
            columns={
                "mes": "Mês",
                "Quantidade": "Atendimentos",
                "Qtd Plantão": "Plantões",
                "Media_Real_Mes": "Média do Médico",
                "Media_Especialidade": "Média da Especialidade",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )