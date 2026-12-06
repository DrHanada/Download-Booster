# Download-Booster

Firefox 109以降向けの、通常ダウンロードとHTTP Range並列ダウンロードを切り替える小さなアドオンです。Python Native Messagingホストを併用します。

## 構成

- `extension/`: Firefox拡張機能
- `native-host/download_booster.py`: ダウンロード処理
- `native-host/install_windows.bat`: Windows向けマニフェスト登録
- `native-host/install_unix.py`: Linux/macOS向けマニフェスト登録

## 準備

1. Python 3をインストールします。
2. リポジトリ内の `native-host/install_windows.bat` または `install_unix.py` を実行します。
3. Firefoxで `about:debugging#/runtime/this-firefox` を開きます。
4. 「一時的なアドオンを読み込む」から `extension/manifest.json` を選択します。

## 使用方法

リンクを右クリックし、次を選択します。

- `並列ダウンロードで保存`: Range対応を確認し、対応時は分割ダウンロードします。非対応時やエラー時は通常ダウンロードへフォールバックします。
- `通常ダウンロードで保存`: 常に通常ダウンロードを使用します。

ツールバーのポップアップから保存先ディレクトリとモードを設定できます。ポップアップで選択したモードは設定保存用です。現在の右クリックメニューには明示的な通常／並列項目があります。

## セキュリティ制約

- HTTP/HTTPS URLのみ許可
- 保存先はローカルファイルシステム上で指定可能
- Range使用時はETagまたはLast-Modifiedで更新検知を試行
- Cookieや認証ヘッダーは引き継ぎません
- 1ダウンロードあたり最大16接続

## 動作確認

ローカルのテストサーバーを起動し、リンクを右クリックして動作確認できます。

```bash
python native-host/download_booster.py
```

Native Messagingプロトコルはブラウザーが標準入力／標準出力へ4バイト長＋JSONを送受信する形式です。
