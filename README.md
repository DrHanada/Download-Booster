# Download-Booster

**Version: 0.2.0**

Firefox向けの、通常ダウンロードとHTTP Range並列ダウンロードを切り替えるアドオンです。Python Native Messagingホストを併用します。

## 構成

- `extension/`: Firefox拡張機能
- `native-host/download_booster.py`: ダウンロード処理
- `native-host/install_unix.py`: Linux/macOSでNative Messagingホストを登録
- `native-host/install_windows.bat` と `install_windows.py`: WindowsでNative Messagingホストを登録

## セットアップ

1. Python 3をインストールし、このリポジトリをローカルに保存します。
2. Windows PowerShellでは、リポジトリのルートから次を実行します。

   ```powershell
   .\native-host\install_windows.bat
   ```

   インストーラーは、実行中のPythonの絶対パスとホストスクリプトを含むNative Messagingマニフェストを作成し、現在のWindowsユーザーのFirefox用レジストリキーに登録します。単にJSONファイルを配置するだけではFirefoxにホストが登録されないため、このインストーラーを使用してください。

   Linux/macOSではリポジトリのルートから次を実行します。

   ```bash
   python3 native-host/install_unix.py
   ```

3. Firefoxで `about:debugging#/runtime/this-firefox` を開き、「一時的なアドオンを読み込む」から `extension/manifest.json` を選択します。AMO署名済みアドオンを使う場合は、署名済みXPIをインストールします。
4. Firefoxを完全に終了して再起動します。

リポジトリを別の場所へ移動した場合は、該当OSのインストーラーを再実行してください。Windowsの登録は現在のユーザーのみ対象です。

## 使用方法

ページ上のリンクを右クリックし、次のいずれかを選択します。

- **並列ダウンロードで保存**: Range対応を確認し、対応時は分割ダウンロードします。Range非対応や並列転送失敗時は通常方式へフォールバックします。
- **通常ダウンロードで保存**: 通常方式でダウンロードします。

ツールバーのポップアップではモードと保存先を設定でき、ダウンロードの進捗・履歴も確認できます。履歴は拡張機能のローカルストレージに最大30件保存されます。

## トラブルシューティング

「No such native application download_booster」と表示される場合は、Windowsでは `install_windows.bat` を再実行し、出力されたマニフェストの場所を確認してからFirefoxを完全終了・再起動してください。Native hostのエラーはLinux/macOSでは `~/.cache/download-booster/native-host.log` に記録されます。詳細は [docs/native-host-troubleshooting.md](docs/native-host-troubleshooting.md) を参照してください。

## 制約・プライバシー

- HTTP/HTTPS URLのみを扱います。
- Cookieや認証ヘッダーは補助プログラムへ引き継ぎません。そのため、認証が必要なダウンロードは利用できない場合があります。
- 並列ダウンロードは最大16接続です。
- 拡張機能はダウンロード履歴を端末内の拡張機能ストレージに保存します。診断ログはローカルに記録し、外部へ送信しません。
