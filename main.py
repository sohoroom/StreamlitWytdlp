# main.py
import streamlit as st
import subprocess
import os
from pathlib import Path

st.title("🎬 YouTube 下載器")

query = st.text_input("搜尋關鍵字或影片網址")
format_type = st.selectbox("下載類型", ["影片+音訊", "僅音訊(mp3)", "僅影片"])
quality = st.selectbox("品質", ["最高", "1080p", "720p", "480p"])

if st.button("搜尋並下載"):
    with st.spinner("處理中..."):
        cmd = ["yt-dlp"]
        
        if format_type == "僅音訊(mp3)":
            cmd += ["-x", "--audio-format", "mp3", "--audio-quality", "0"]
        else:
            res_map = {"最高": "best", "1080p": "best[height<=1080]", 
                       "720p": "best[height<=720]", "480p": "best[height<=480]"}
            cmd += ["-f", res_map[quality], "-o", str(Path.home() / "Downloads/%(title)s.%(ext)s")]
        
        cmd.append(query)
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0:
            st.success("✅ 下載完成！")
        else:
            st.error(f"❌ 錯誤：{result.stderr}")