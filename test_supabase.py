import streamlit as st

url = st.secrets["supabase"]["url"]
key = st.secrets["supabase"]["key"]

st.write("URL 확인:", url)
st.write("키 시작 부분:", key[:10])
st.write("키 길이:", len(key))
st.write("앞뒤 공백 여부:", key != key.strip())


import streamlit as st
from supabase_client import get_supabase_client

st.title("Supabase 연결 테스트")

try:
    supabase = get_supabase_client()

    response = (
        supabase
        .table("companies")
        .select("id")
        .limit(1)
        .execute()
    )

    st.success("Supabase 데이터베이스 연결 성공!")
    st.write("테이블 조회 결과:", response.data)

except Exception as e:
    st.error("연결에 실패했습니다.")
    st.write(str(e))
