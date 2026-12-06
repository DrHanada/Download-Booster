# Download-Booster

Firefox 109以降向けの、通常ダウンロードとHTTP Range並列ダウンロードを切り替える小さなアドオンです。Python Native Messagingホストを併用します。

## 構成

- `extension/`: Firefox拡張機能
- `native-host/download_booster.py`: ダウンロード処理
- `native-host/install_windows.bat`: Windows向けマニフェスト登録
- `native-host/install_unix.py`: Linux/macOS向けマニフェスト登録

## 準備

1. Python 3をインストールします。
2. リポジトリをローカルに保存した状態で、Linux/macOSではリポジトリのルートから `python3 native-host/install_unix.py` を実行します。Windowsでは `native-host/install_windows.bat` を実行します。Unixインストーラーは実行権限を設定し、通常のFirefox、Firefox Snap、およびFlatpak用のユーザーマニフェスト場所に登録します。Firefoxの配布形態によっては、実際に使用中の設定先にマニフェストを手動配置する必要があります。
3. Firefoxで `about:debugging#/runtime/this-firefox` を開きます。
4. 「一時的なアドオンを読み込む」から `extension/manifest.json` を選択します。
5. マニフェスト登録後、Firefoxを完全に終了して再起動します。

> `native-host/download_booster.json` は参考用テンプレートです。実際のホストパスを含む登録ファイルはインストーラーが生成します。リポジトリを移動した場合はインストーラーを再実行してください。

## 使用方法

リンクを右クリックし、次を選択します。

- `並列ダウンロードで保存`: Range対応を確認し、対応時は分割ダウンロードします。非対応時やエラー時は通常ダウンロードへフォールバックします。
- `通常ダウンロードで保存`: 常に通常ダウンロードを使用します。

ツールバーのポップアップから保存先ディレクトリとモードを設定できます。ポップアップで選択したモードは設定保存用です。現在の右クリックメニューには明示的な通常／並列項目があります。

## Native host が見つからない場合

「No such native application download_booster」は、ダウンロード先サーバーではなく、FirefoxがNative Messagingの登録ファイルを見つけられない場合に表示��れます。UbuntuのFirefox Snapでは通常の `~/.mozilla` とは別の設定領域を使うことがあるため、上記インストーラーを再実行して表示された登録先を確認してください。

それでも解決しない場合は、次を確認してください。

1. `python3 native-host/install_unix.py` がエラーなく完了し、Firefoxが読み込む `download_booster.json` が存在すること。
2. 登録ファイル内の `path` が実際の `native-host/download_booster.py` の絶対パスであり、そのファイルが実行可能であること。
3. `allowed_extensions` に `download-booster@local` が含まれていること。
4. 一時アドオンを再読み込みした場合は、アドオンIDが `extension/manifest.json` の `browser_specific_settings.gecko.id` と一致すること。
5. Firefoxを完全終了して再起動していること。

## セキュリティ制約

- HTTP/HTTPS URLのみ許可
- 保存先はローカルファイルシステム上で指定可能
- Range使用時はETagまたはLast-Modifiedで更新検知を試行
- Cookieや認証ヘッダーは引き継ぎません
- 1ダウンロードあたり最大16接続

## 動作確認

Native MessagingホストはFirefoxから起動され、標準入力／標準出力の4バイト長＋JSON形式で通信します。
