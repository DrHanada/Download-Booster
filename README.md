# Download-Booster

**Version: 0.2.0**

Firefox向けの、通常ダウンロードとHTTP Range並列ダウンロードを切り替えるアドオンです。Python Native Messagingホストを併用します。

## Windows セットアップ

1. Python 3をインストールし、`python.exe` がPATHから実行できるようにします。
2. リポジトリのルートでPowerShellを開き、次を実行します。

   ```powershell
   .\native-host\install_windows.bat
   ```

   インストーラーはFirefoxが直接起動できる小さなNative Messagingランチャーを.NETで作成し、Pythonホストへ標準入出力を中継します。実際のホストマニフェストを生成して、現在のWindowsユーザーの32bit/64bit Firefox用レジストリビューに登録します。`py.exe` ランチャーは必要ありません。

3. Firefoxを完全終了して再起動します。AMO署名済みアドオンを利用する場合は署名済みXPIをインストールしてください。開発時は `about:debugging#/runtime/this-firefox` から `extension/manifest.json` を読み込めます。

リポジトリを別の場所へ移動した場合はインストーラーを再実行してください。生成ランチャーは `native-host/download_booster_host.exe` にあります。

## Linux/macOS セットアップ

リポジトリのルートで実行し、Firefoxを完全終了して再起動してください。

```bash
python3 native-host/install_unix.py
```

## 使用方法

ページ上のリンクを右クリックし、並列ダウンロードまたは通常ダウンロードを選択します。並列モードはHTTP Range対応を確認し、非対応や並列転送失敗時は通常方式へフォールバックします。ポップアップから保存先を設定し、進捗と履歴を確認できます。

## トラブルシューティング

「No such native application download_booster」が出る場合、Windowsでは `install_windows.bat` を再実行してからFirefoxを完全再起動してください。登録されたマニフェストは `%LOCALAPPDATA%\Mozilla\NativeMessagingHosts\download_booster.json` にあります。Linux/macOSの診断ログは `~/.cache/download-booster/native-host.log` です。

## 制約・プライバシー

- HTTP/HTTPS URLのみを扱います。
- Cookieや認証ヘッダーは補助プログラムへ引き継ぎません。認証が必要なダウンロードは利用できない場合があります。
- 並列ダウンロードは最大16接続です。
- ダウンロード履歴と診断ログは端末内に保存し、外部へ送信しません。
