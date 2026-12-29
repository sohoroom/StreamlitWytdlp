import sys
import subprocess
import tempfile
from pathlib import Path
import streamlit as st

st.title("🎬 YouTube 下載器")

query = st.text_input("搜尋關鍵字或影片網址").strip()
format_type = st.selectbox("下載類型", ["影片+音訊", "僅音訊(mp3)", "僅影片"])
quality = st.selectbox("品質", ["最高", "1080p", "720p", "480p"])

if st.button("搜尋並下載"):
    if not query:
        st.warning("請先輸入搜尋關鍵字或影片網址。")
        st.stop()

    with st.spinner("處理中..."):
        with tempfile.TemporaryDirectory() as tmpdir:
            out_tmpl = str(Path(tmpdir) / "%(title)s.%(ext)s")
            cmd = [sys.executable, "-m", "yt_dlp", "--no-playlist", "-o", out_tmpl]

            if format_type == "僅音訊(mp3)":
                cmd += ["-x", "--audio-format", "mp3", "--audio-quality", "0"]
            else:
                res_map = {
                    "最高": "best",
                    "1080p": "best[height<=1080]",
                    "720p": "best[height<=720]",
                    "480p": "best[height<=480]",
                }
                cmd += ["-f", res_map[quality]]

            cmd.append(query)
            result = subprocess.run(cmd, capture_output=True, text=True)

            if result.returncode != 0:
                st.error(f"❌ 錯誤：{result.stderr}")
            else:
                files = list(Path(tmpdir).iterdir())
                if not files:
                    st.warning("執行完成但找不到輸出檔案，請檢查關鍵字或網址。")
                else:
                    target = files[0]
                    st.success("✅ 下載完成！")
                    st.download_button(
                        label=f"儲存 {target.name}",
                        data=target.read_bytes(),
                        file_name=target.name,
                    )