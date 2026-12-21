import streamlit as st
from ..db import q

def login():
    if st.session_state.get('user'): return True
    st.sidebar.markdown('### 🔐 Đăng nhập')
    u=st.sidebar.text_input('Tên đăng nhập')
    p=st.sidebar.text_input('Mật khẩu', type='password')
    if st.sidebar.button('Đăng nhập', use_container_width=True):
        row=q('SELECT username,role,full_name FROM users WHERE username=? AND password=?',(u,p),one=True)
        if row:
            st.session_state.update(user=row['username'], role=row['role'], full_name=row['full_name'] or row['username'])
            st.rerun()
        else: st.sidebar.error('Tên đăng nhập hoặc mật khẩu không đúng.')
    return False

def logout():
    if st.session_state.get('user') and st.sidebar.button('Đăng xuất', use_container_width=True):
        for k in ['user','role','full_name']: st.session_state.pop(k,None)
        st.rerun()

def require_admin():
    if st.session_state.get('role')!='Admin':
        st.error('Bạn không có quyền thực hiện thao tác này.'); st.stop()
