import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import streamlit as st

st.title("🎬 YouTube 下載器")


def _run_version(cmd: list[str]) -> str:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=10,
        )
        output = (proc.stdout or proc.stderr or "").strip()
        if proc.returncode != 0:
            return f"❌ 查詢失敗 (rc={proc.returncode}): {output or '無輸出'}"
        return output.splitlines()[0] if output else "❌ 無版本輸出"
    except FileNotFoundError:
        return "❌ 找不到執行檔"
    except subprocess.TimeoutExpired:
        return "⚠️ 查詢逾時"


@st.cache_data(show_spinner=False)
def inspect_environment() -> dict[str, str]:
    node_path = shutil.which("node")
    ffmpeg_path = shutil.which("ffmpeg")
    ytdlp_path = shutil.which("yt-dlp")

    node_ver = _run_version([node_path, "-v"]) if node_path else "❌ 未安裝"
    ffmpeg_ver = (
        _run_version([ffmpeg_path, "-version"]) if ffmpeg_path else "❌ 未安裝"
    )
    ytdlp_ver = _run_version([sys.executable, "-m", "yt_dlp", "--version"])

    return {
        "node_path": node_path or "❌ 未找到",
        "node_ver": node_ver,
        "ytdlp_path": ytdlp_path or f"(module) {sys.executable} -m yt_dlp",
        "ytdlp_ver": ytdlp_ver,
        "ffmpeg_path": ffmpeg_path or "❌ 未找到",
        "ffmpeg_ver": ffmpeg_ver,
    }


env_info = inspect_environment()

with st.expander("環境版本與路徑檢查", expanded=True):
    st.markdown(
        f"""
- **Node.js 路徑**：`{env_info["node_path"]}`
- **Node.js 版本**：`{env_info["node_ver"]}`
- **yt-dlp 路徑**：`{env_info["ytdlp_path"]}`
- **yt-dlp 版本**：`{env_info["ytdlp_ver"]}`
- **ffmpeg 路徑**：`{env_info["ffmpeg_path"]}`
- **ffmpeg 版本**：`{env_info["ffmpeg_ver"]}`
"""
    )

query = st.text_input("搜尋關鍵字或影片網址").strip()
format_type = st.selectbox("下載類型", ["影片+音訊", "僅音訊(mp3)", "僅影片"])
quality = st.selectbox("品質", ["最高", "1080p", "720p", "480p"])

if st.button("搜尋並下載"):
    if not query:
        st.warning("請先輸入搜尋關鍵字或影片網址。")
        st.stop()

    target_input = (
        query if query.startswith(("http://", "https://")) else f"ytsearch1:{query}"
    )

    with st.spinner("處理中..."):
        with tempfile.TemporaryDirectory() as tmpdir:
            out_tmpl = str(Path(tmpdir) / "%(title)s.%(ext)s")
            cmd = [
                sys.executable,
                "-m",
                "yt_dlp",
                "--no-playlist",
                "-o",
                out_tmpl,
            ]

            # 明確以路徑指定 JS runtime（若容器內抓不到 node 則退回預設）
            node_exec = shutil.which("node")
            if node_exec:
                cmd += ["--js-runtimes", f"node:{node_exec}"]

            if format_type == "僅音訊(mp3)":
                cmd += ["-x", "--audio-format", "mp3", "--audio-quality", "0"]
            elif format_type == "僅影片":
                res_map = {
                    "最高": "bv*/b",
                    "1080p": "bv*[height<=1080]/b[height<=1080]",
                    "720p": "bv*[height<=720]/b[height<=720]",
                    "480p": "bv*[height<=480]/b[height<=480]",
                }
                cmd += ["-f", res_map[quality]]
            else:
                if quality != "最高":
                    height_map = {
                        "1080p": "bv*[height<=1080]+ba/b[height<=1080]/best",
                        "720p": "bv*[height<=720]+ba/b[height<=720]/best",
                        "480p": "bv*[height<=480]+ba/b[height<=480]/best",
                    }
                    cmd += ["-f", height_map[quality]]
                cmd += ["--merge-output-format", "mp4"]

            cmd.append(target_input)
            result = subprocess.run(cmd, capture_output=True, text=True)

            if result.returncode != 0:
                st.error(f"❌ 錯誤：\n{result.stderr}")
            else:
                files = [p for p in Path(tmpdir).iterdir() if p.is_file()]
                if not files:
                    st.warning("執行完成但找不到輸出檔案，請檢查關鍵字或網址。")
                else:
                    files.sort(key=lambda p: p.stat().st_size, reverse=True)
                    target = files[0]
                    st.success("✅ 下載完成！")
                    st.download_button(
                        label=f"儲存 {target.name}",
                        data=target.read_bytes(),
                        file_name=target.name,
                    )