"""CSS đáp ứng nhiều cỡ màn hình. Selector có tiền tố html body để thắng CSS cũ bất kể thứ tự nạp."""
import streamlit as st

CSS = """<style>
/* Sidebar đã thu gọn thì không được giữ chỗ (CSS cũ ép 235px) */
html body section[data-testid="stSidebar"][aria-expanded="false"],
html body section[data-testid="stSidebar"][aria-expanded="false"] > div{min-width:0!important;max-width:0!important}
html body .mv-table-scroll, html body .mv-table-wrap{overflow-x:auto!important}
html body .mv-header-meta, html body .mv-legend-row{flex-wrap:wrap}
html body :is(button,input,textarea,[role="radio"]):focus-visible{outline:2px solid #FDB71A;outline-offset:2px}

/* Laptop nhỏ, tablet: tối đa 2 cột mỗi hàng */
@media (max-width:1100px){
 html body [data-testid="stHorizontalBlock"]{flex-wrap:wrap!important;align-items:stretch!important}
 html body [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]{min-width:calc(50% - .6rem)!important;flex:1 1 calc(50% - .6rem)!important}
}
/* Điện thoại: 1 cột, nút đủ lớn để chạm */
@media (max-width:640px){
 html body [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]{min-width:100%!important;flex-basis:100%!important}
 html body section[data-testid="stSidebar"][aria-expanded="true"],
 html body section[data-testid="stSidebar"][aria-expanded="true"] > div{min-width:min(280px,85vw)!important;max-width:85vw!important}
 html body .block-container{padding:4rem .6rem 1rem!important}
 html body .mv-main-title{font-size:1.25rem!important;line-height:1.3}
 html body .mv-table{min-width:520px;font-size:13px!important}
 html body .mv-kpi-label, html body .mv-kpi-sub{font-size:13px!important;white-space:normal!important}
 html body .stButton button, html body .stDownloadButton button{min-height:44px;width:100%}
}
@media (prefers-reduced-motion:reduce){html body *{transition:none!important;animation:none!important}}
</style>"""


def inject_responsive_css():
    st.markdown(CSS, unsafe_allow_html=True)
