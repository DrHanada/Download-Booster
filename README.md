# Download-Booster

**Version: 0.1.1**

Firefox向けの、通常ダウンロードとHTTP Range並列ダウンロードを切り替えるアドオンです。Python Native Messagingホストを併用します。

## 構成

- `extension/`: Firefox拡張機能
- `native-host/download_booster.py`: ダウンロード処理
- `native-host/install_unix.py`: Linux/macOSでNative Messagingホストを登録
- `native-host/install_windows.bat`: WindowsでNative Messagingホストを登録

## セットアップ

1. Python 3をインストールし、このリポジトリをローカルに保存します。
2. Windows PowerShellでは、リポジトリのルートで次のように実行します。PowerShellはカレントディレクトリのコマンドを名前だけでは実行しないため、` .\ `（ドットとバックスラッシュ）を付けてください。

   ```powershell
   .\native-host\install_windows.bat
   ```

   コマンドプロンプト（cmd.exe）では次のように実行できます。

   ```cmd
   native-host\install_windows.bat
   ```

   Linux/macOSではリポジトリのルートから `python3 native-host/install_unix.py` を実行します。
3. Firefoxで `about:debugging#/runtime/this-firefox` を開き、「一時的なアドオンを読み込む」から `extension/manifest.json` を選択します。
4. Firefoxを完全に終了して再起動します。

インストーラーが実際のホストパスを含むNative Messagingマニフェストを生成します。リポジトリを移動した場合はインストーラーを再実行してください。

## 使用方法

ページ上のリンクを右クリックし、次のいずれかを選択します。

- **並列ダウンロードで保存**: Range対応を確認し、対応時は分割ダウンロードします。Range非対応や並列転送失敗時は通常方式へフォールバックします。
- **通常ダウンロードで保存**: 通常方式でダウンロードします。

ツールバーのポップアップではモードと保存先を設定でき、ダウンロードの進捗・履歴も確認できます。履歴は拡張機能のローカルストレージに最大30件保存されます。

## トラブルシューティング

「Native hostとの接続が切断されました」と表示される場合は、Linux/macOSでは `python3 native-host/install_unix.py` を再実行し、Firefoxを完全終了して再起動してください。診断ログは `~/.cache/download-booster/native-host.log` にあります。詳細は [docs/native-host-troubleshooting.md](docs/native-host-troubleshooting.md) を参照してください。

## 制約・プライバシー

- HTTP/HTTPS URLのみを扱います。
- Cookieや認証ヘッダーは補助プログラムへ引き継ぎません。そのため、認証が必要なダウンロードは利用できない場合があります。
- 並列ダウンロードは最大16接続です。
- 拡張機能はダウンロード履歴を端末内の拡張機能ストレージに保存します。診断ログはローカルに記録し、外部へ送信しません。
