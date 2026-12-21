import streamlit as st
from pathlib import Path

# ============================================================
# BIDV BRAND COLORS
# ============================================================

BIDV_GREEN = "#006B68"
BIDV_GREEN_DARK = "#005653"
BIDV_YELLOW = "#FDB71A"

WHITE = "#FFFFFF"
TEXT = "#263238"
MUTED = "#6B7280"
BORDER = "#D9E2E1"
BACKGROUND = "#F7F9F9"
SIDEBAR_BG = BIDV_GREEN_DARK


# ============================================================
# GLOBAL BIDV THEME
# ============================================================

def inject_theme_css():

    st.markdown(
        f"""
        <style>

        .bidv-header {{
            background-color: #FFFFFF; 
            border-left: 5px solid #006B68; 
            border-bottom: 1px solid #D9E2E1; 
            border-radius: 0 8px 8px 0; 
            padding: 14px 18px;
            margin-bottom: 18px;
        }}
        
        .bidv-header-title {{
            color: #006B68 !important;

            font-size: 25px !important;

            font-weight: 800 !important;

            line-height: 1.2 !important;

            margin: 0 !important;
        }}

        .bidv-header-subtitle {{
            color: #6B7280 !important;

            font-size: 13px !important;

            font-weight: 500 !important;

            line-height: 1.4 !important;

            margin-top: 5px !important;
        }}

        /* ==================================================
           1. APP
           ================================================== */

        .stApp {{
            background-color: {BACKGROUND};
        }}

        .main .block-container {{
            padding-top: 1.2rem;
            padding-bottom: 2rem;
        }}


        /* ==================================================
           2. STREAMLIT TOP HEADER
           ================================================== */

        header[data-testid="stHeader"] {{
            border-top: 4px solid {BIDV_GREEN};
            background-color: #FFFFFF;
        }}


        /* ==================================================
           3. SIDEBAR BACKGROUND
           ================================================== */

        section[data-testid="stSidebar"] {{
            background-color: {SIDEBAR_BG};
        }}

        /* Chữ khu vực đăng nhập */
        section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {{
            color: #FFFFFF !important;
            font-weight: 700 !important;
        }}

        section[data-testid="stSidebar"] [data-testid="stTextInput"] label {{
            color: #FFFFFF !important;
            font-weight: 700 !important;
        }}

        /* Tiêu đề Đăng nhập */
        section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h1,
        section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h2,
        section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h3 {{
            color: #FFFFFF !important;
            font-weight: 700 !important;
        }}

        /* ==================================================
           4. SIDEBAR MENU - TEXT
           ================================================== */

        section[data-testid="stSidebar"]
        [data-testid="stRadio"] label {{
            color: #FFFFFF !important;

            font-size: 14px !important;

            font-weight: 600 !important;

            padding: 8px 10px !important;

            border-radius: 6px !important;

            margin: 2px 0 !important;
        }}

        /* Tất cả text bên trong menu */
        section[data-testid="stSidebar"]
        [data-testid="stRadio"] label span,
        section[data-testid="stSidebar"]
        [data-testid="stRadio"] label p,
        section[data-testid="stSidebar"]
        [data-testid="stRadio"] label div {{
            color: #FFFFFF !important;
        }}

        /* Hover */
        section[data-testid="stSidebar"]
        [data-testid="stRadio"] label:hover {{
            background-color: rgba(255,255,255,0.12) !important;
        }}

        /* Menu đang chọn */
        section[data-testid="stSidebar"]
        [data-testid="stRadio"] label:has(input:checked) {{
            background-color: {BIDV_YELLOW} !important;
        }}

        /* Chữ menu đang chọn */
        section[data-testid="stSidebar"]
        [data-testid="stRadio"] label:has(input:checked),
        section[data-testid="stSidebar"]
        [data-testid="stRadio"] label:has(input:checked) span,
        section[data-testid="stSidebar"]
        [data-testid="stRadio"] label:has(input:checked) p,
        section[data-testid="stSidebar"]
        [data-testid="stRadio"] label:has(input:checked) div {{
            color: #173B39 !important;
        }}


        /* ==================================================
           5. SIDEBAR BUTTON
           ================================================== */

        section[data-testid="stSidebar"]
        div[data-testid="stButton"] > button {{
            color: {BIDV_YELLOW} !important;

            background-color: transparent !important;

            border: 1px solid {BIDV_YELLOW} !important;

            border-radius: 6px !important;

            font-weight: 700 !important;
        }}

        section[data-testid="stSidebar"]
        div[data-testid="stButton"] > button:hover {{
            background-color: {BIDV_YELLOW} !important;

            color: #173B39 !important;
        }}


        /* ==================================================
           6. MAIN CONTENT - TEXT
           ================================================== */

        .main [data-testid="stMarkdownContainer"] p {{
            color: #263238 !important;
        }}

        .main [data-testid="stMarkdownContainer"] li {{
            color: #263238 !important;
        }}

        .main [data-testid="stMarkdownContainer"] strong {{
            color: #263238 !important;
        }}

        .main label {{
            color: #263238 !important;
        }}


        /* ==================================================
           7. MAIN CONTENT - HEADINGS
           ================================================== */

        .main h1,
        .main h2,
        .main h3 {{
            color: {BIDV_GREEN} !important;

            font-weight: 750 !important;
        }}

        .main [data-testid="stMarkdownContainer"] h1,
        .main [data-testid="stMarkdownContainer"] h2,
        .main [data-testid="stMarkdownContainer"] h3 {{
            color: {BIDV_GREEN} !important;
        }}


        /* ==================================================
           8. CAPTION
           ================================================== */

        .main [data-testid="stCaptionContainer"] {{
            color: #59636A !important;
        }}


        /* ==================================================
           9. INPUT
           ================================================== */

        .main input,
        .main textarea {{
            color: #263238 !important;

            background-color: #FFFFFF !important;
        }}

        .main input::placeholder,
        .main textarea::placeholder {{
            color: #7A858C !important;
        }}


        /* ==================================================
           10. SELECTBOX
           ================================================== */

        .main [data-baseweb="select"] {{
            color: #263238 !important;

            background-color: #FFFFFF !important;
        }}

        .main [data-baseweb="select"] * {{
            color: #263238 !important;
        }}


        /* ==================================================
           11. BUTTON - MAIN
           ================================================== */

        .main div[data-testid="stButton"]
        > button {{
            color: #263238 !important;

            font-weight: 650 !important;
        }}

        .main div[data-testid="stButton"]
        > button[kind="primary"] {{
            background-color: {BIDV_GREEN} !important;

            border-color: {BIDV_GREEN} !important;

            color: #FFFFFF !important;

            font-weight: 750 !important;
        }}

        .main div[data-testid="stButton"]
        > button[kind="primary"]:hover {{
            background-color: {BIDV_GREEN_DARK} !important;

            border-color: {BIDV_GREEN_DARK} !important;

            color: #FFFFFF !important;
        }}


        /* ==================================================
           12. DATAFRAME
           ================================================== */

        .main [data-testid="stDataFrame"] {{
            border: 1px solid {BORDER};

            border-radius: 8px;

            overflow: hidden;
        }}


        /* ==================================================
           13. DIVIDER
           ================================================== */

        .main hr {{
            border-color: {BORDER} !important;
        }}

        </style>
        """,
        unsafe_allow_html=True,
    )

# ============================================================
# HEADER
# ============================================================

def render_app_header():

    st.markdown(
        """
<div class="bidv-header">
    <div class="bidv-header-title">MODEL INVENTORY SYSTEM</div>
    <div class="bidv-header-subtitle">
        Hệ thống quản lý danh mục và vòng đời mô hình
    </div>
</div>
        """,
        unsafe_allow_html=True,
    )


# ============================================================
# SIDEBAR BRAND
# ============================================================

def render_sidebar_brand():

    # LOGO BIDV
    logo_path = (
        Path(__file__).resolve().parent
        / "assets"
        / "bidv_logo.png"
    )

    if logo_path.exists():
        st.sidebar.image(
            str(logo_path),
            width=200,
        )

    # BIDV / MODEL INVENTORY SYSTEM
    # st.sidebar.markdown(
    #     f"""
    #     <div style="
    #         padding: 8px 4px 14px 4px;
    #         margin-bottom: 12px;
    #         border-bottom: 1px solid rgba(255,255,255,0.20);
    #     ">
    #         # <div style="
    #         #     color: {BIDV_YELLOW};
    #         #     font-size: 24px;
    #         #     font-weight: 800;
    #         # ">
    #         #     BIDV
    #         # </div>
    #         <div style="
    #             color: white;
    #             font-size: 12px;
    #             margin-top: 4px;
    #         ">
    #             MODEL INVENTORY SYSTEM
    #         </div>
    #     </div>
    #     """,
    #     unsafe_allow_html=True,
    # )


# ============================================================
# SIDEBAR USER
# ============================================================

def render_sidebar_user(full_name, role):

    st.sidebar.markdown(
        "### 👤 Người dùng"
    )

    st.sidebar.write(full_name)

    st.sidebar.caption(
        f"Quyền: {role}"
    )

    st.sidebar.markdown("---")