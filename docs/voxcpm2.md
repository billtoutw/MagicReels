# jt-live-whisper 與 VoxCPM2 本機配音

MagicReels v0.6.0 的 Apple Silicon 配音入口使用 [jt-live-whisper v2.34.1](https://github.com/jasoncheng7115/jt-live-whisper/tree/v2.34.1) 及 [VoxCPM2 8-bit](https://huggingface.co/mlx-community/VoxCPM2-8bit/tree/d52725898a0675703f7f9ddc5a4d1a3cdbb99032)，固定 10 步、原速。準備 Apple Silicon Mac、16 GB 以上記憶體、FFmpeg，以及你有權使用的乾淨參考錄音與相符逐字稿。Windows、Linux 及其他硬體請看 [跨平台配音與 WAV 匯出](#cross-platform-tts)。

## 安裝與匯入聲音

新安裝請依 [上游安裝與使用說明](https://jasoncheng7115.github.io/jt-live-whisper/usage.html)準備 macOS，再以固定版本安裝。已有相容環境可直接設定 `JTLW_ROOT`。

```sh
JTLW_ROOT="$HOME/Apps/jt-live-whisper"
git clone --depth 1 --branch v2.34.1 https://github.com/jasoncheng7115/jt-live-whisper.git "$JTLW_ROOT"
(cd "$JTLW_ROOT" && ./install.sh)
```

安裝時啟用本機文字轉語音，下載 MLX 模型與台灣念法資源。使用 `./start.sh --webui` 啟動上游介面，從「文字內容朗讀」的「管理聲音」匯入參考錄音及逐字稿。執行 `./start.sh --tts-list` 可查聲音 ID。兩個指令均在 jt-live-whisper 目錄執行。匯入的錄音與逐字稿留在本機。

回到 MagicReels 倉庫根目錄，安裝 CLI 到上游的獨立環境：

```sh
"$JTLW_ROOT/venv/bin/python" -m pip install .
export PYTHONPATH="$JTLW_ROOT${PYTHONPATH:+:$PYTHONPATH}"
VOXCPM2="$JTLW_ROOT/venv/bin/magicreels-voxcpm2"
"$VOXCPM2" --help
```

## 語意分段與試聽

以 `script.txt` 保存正常繁體口白，另用 `segments.json` 列出完整語意段落。每段可包含多句，兩檔文字依序一致，允許空白和換行差異。例如，以下兩個段落會各合成一次：

```json
[
  "一篇文章，裝得下許多細節。六十秒的影片，該先說哪一件事？",
  "先選一個觀眾最在意的問題。用一句話，寫出影片要給的答案。"
]
```

先核對全稿計畫，再取相鄰段落另做試聽稿與段落計畫。每次使用新目錄，將 `YOUR_VOICE_ID` 換成已匯入的聲音 ID。

```sh
"$VOXCPM2" --script work/my-reel/script.txt --segments work/my-reel/segments.json \
  --plan-only --out work/my-reel/plan-v1

"$VOXCPM2" --script work/my-reel/preview.txt --segments work/my-reel/preview-segments.json \
  --voice YOUR_VOICE_ID --out work/my-reel/preview-v1
```

先試聽音色、台灣華語口音、正式名稱、數字讀法與段落銜接。短段核准後，可用全稿與原段落計畫輸出新版完整旁白。需要保留已核准的試聽 PCM 時，只生成其餘段落，再按 [音檔銜接](workflow.md#external-audio-handoff)組裝。若只需調整停頓，剪修段間純靜音並保留口白樣本。

輸出包含正常稿 `display-script.txt`、實際送入模型的 `synthesis-input.txt`、分段音檔、`narration.wav`、`narration.mp3` 及 `audio-map.json`。WAV 為 48 kHz／16-bit 單聲道 PCM。CLI 在段落之間插入 160 ms 數位靜音，保留各段實際音訊。試聽完整旁白後依 [製作指南](workflow.md#2-生成並確認聲音)保存核准，再按實際音訊對齊字幕。

<a id="cross-platform-tts"></a>

## 跨平台配音與 WAV 匯出

- **Windows ＋ NVIDIA**：依 [jt-live-whisper 的安裝說明](https://jasoncheng7115.github.io/jt-live-whisper/sop.html)在安裝目錄執行 `.\install.ps1 -LocalTTS`。上游支援本機 CUDA BF16（beta），建議有 8 GB 以上顯示記憶體，驅動須支援 CUDA 12.8 以上。語音合成的位置選「本機（NVIDIA 顯示卡，beta）」。
- **Linux ＋ NVIDIA**：依同一份上游說明啟用自架 GPU 伺服器的文字轉語音，合成位置選 GPU 伺服器，模型選 VoxCPM2。此路徑使用 CUDA BF16。
- **Intel Mac 或欠缺相容 GPU 的電腦**：可以讓相容的電腦合成後帶回 WAV，也可連線到自架 jt-live-whisper GPU 後端。

在 jt-live-whisper 匯入已授權的參考錄音與逐字稿，選定 VoxCPM2 及該聲音。先按語意準備相鄰短段，用「文字轉語音檔」輸出 WAV 試聽。確認後生成旁白，保留正常稿與已核准音檔，按 [外部 WAV 銜接](workflow.md#external-audio-handoff)接回 MagicReels。跨平台使用同一份已核准的 WAV，可保留該版本的音色、停頓和音訊樣本。

Windows 與 Linux 的合成方式依上游支援列出。MagicReels 的 `magicreels-voxcpm2` 自動入口已在 Apple Silicon 實測，Windows 與 Linux 的完整流程仍待實機驗證。

## 公開試聽

[網站試聽](https://magicreels-workflow.billtoutw.chatgpt.site/#story)與 [GitHub Release 音檔](https://github.com/billtoutw/MagicReels/releases/download/v0.6.0/MagicReels-Bill-VoxCPM2-demo.mp3)是同一個已核准的 27 秒 MP3。內容為[原始範例稿](../examples/first-reel/script.txt)的前兩個語意段落（前八句），使用 Bill 的聲音本機生成。SHA-256 為 `b71192686cbb67b123494300169868b6d53184a37e4b70ff052850dd021911b2`。
