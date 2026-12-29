import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path
import streamlit as st

st.title("🎬 YouTube 下載器")

DENO_DIR = Path.home() / ".deno"
DENO_BIN = DENO_DIR / "bin" / "deno"


def _run_version(cmd: list[str]) -> str:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=15,
        )
        output = (proc.stdout or proc.stderr or "").strip()
        if proc.returncode != 0:
            return f"❌ 查詢失敗 (rc={proc.returncode}): {output or '無輸出'}"
        return output.splitlines()[0] if output else "❌ 無版本輸出"
    except FileNotFoundError:
        return "❌ 找不到執行檔"
    except subprocess.TimeoutExpired:
        return "⚠️ 查詢逾時"


def _find_deno() -> str | None:
    if DENO_BIN.exists() and os.access(DENO_BIN, os.X_OK):
        return str(DENO_BIN)
    return shutil.which("deno")


def install_deno() -> tuple[bool, str]:
    existing = _find_deno()
    if existing:
        return True, f"已就緒：{existing}"

    arch = os.uname().machine.lower()
    if arch in ("x86_64", "amd64"):
        asset = "deno-x86_64-unknown-linux-gnu.zip"
    elif arch in ("aarch64", "arm64"):
        asset = "deno-aarch64-unknown-linux-gnu.zip"
    else:
        return False, f"不支援的 CPU 架構：{arch}"

    url = f"https://github.com/denoland/deno/releases/latest/download/{asset}"
    DENO_DIR.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmpdir:
        zip_path = Path(tmpdir) / asset
        urllib.request.urlretrieve(url, zip_path)
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(DENO_DIR)

    # 某些 zip 封裝會解出 deno 在 DENO_DIR/deno 或 DENO_DIR/bin/deno
    extracted = DENO_DIR / "deno"
    if extracted.exists() and not DENO_BIN.exists():
        DENO_BIN.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(extracted), str(DENO_BIN))

    if not DENO_BIN.exists():
        return False, "解壓縮後找不到 deno 執行檔"

    os.chmod(DENO_BIN, 0o755)
    return True, f"安裝完成：{DENO_BIN}"


def inspect_environment() -> dict[str, str]:
    deno_path = _find_deno()
    ffmpeg_path = shutil.which("ffmpeg")
    ytdlp_path = shutil.which("yt-dlp")

    deno_ver = _run_version([deno_path, "-V"]) if deno_path else "❌ 未安裝"
    ffmpeg_ver = (
        _run_version([ffmpeg_path, "-version"]) if ffmpeg_path else "❌ 未安裝"
    )
    ytdlp_ver = _run_version([sys.executable, "-m", "yt_dlp", "--version"])

    return {
        "deno_path": deno_path or "❌ 未找到",
        "deno_ver": deno_ver,
        "ytdlp_path": ytdlp_path or f"(module) {sys.executable} -m yt_dlp",
        "ytdlp_ver": ytdlp_ver,
        "ffmpeg_path": ffmpeg_path or "❌ 未找到",
        "ffmpeg_ver": ffmpeg_ver,
    }


with st.expander("Deno 安裝與環境檢查", expanded=True):
    col1, col2 = st.columns([1, 3])
    with col1:
        if st.button("安裝 / 檢查 Deno"):
            with st.spinner("下載並安裝 Deno 中..."):
                try:
                    ok, msg = install_deno()
                    st.cache_data.clear()
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)
                except Exception as exc:
                    st.error(f"安裝失敗：{exc}")

    env_info = inspect_environment()
    with col2:
        st.markdown(
            f"""
- **Deno 路徑**：`{env_info["deno_path"]}`
- **Deno 版本**：`{env_info["deno_ver"]}`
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

    deno_exec = _find_deno()
    if not deno_exec:
        with st.spinner("首次使用，正在安裝 Deno..."):
            ok, msg = install_deno()
            if not ok:
                st.error(f"❌ 無法啟用 Deno：{msg}")
                st.stop()
            deno_exec = _find_deno()
            st.cache_data.clear()

    target_input = (
        query if query.startswith(("http://", "https://")) else f"ytsearch1:{query}"
    )

    env = os.environ.copy()
    if deno_exec:
        env["PATH"] = f"{Path(deno_exec).parent}:{env.get('PATH', '')}"

    with st.spinner("處理中..."):
        with tempfile.TemporaryDirectory() as tmpdir:
            out_tmpl = str(Path(tmpdir) / "%(title)s.%(ext)s")
            cmd = [
                sys.executable,
                "-m",
                "yt_dlp",
                "--no-playlist",
                "--js-runtimes",
                f"deno:{deno_exec}",
                "--remote-components",
                "ejs:github",
                "-o",
                out_tmpl,
            ]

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
            result = subprocess.run(cmd, capture_output=True, text=True, env=env)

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