## 「Native hostとの接続が切断されました」と表示される場合

LinuxではFirefoxが制限された環境で起動され、シェルの `PATH` からPythonを見つけられないことがあります。最新の `install_unix.py` はインストーラーを実行したPythonの絶対パスを使う起動スクリプトを作成します。リポジトリを更新して、次を実行してください。

```bash
python3 native-host/install_unix.py
```

Firefoxを完全終了して再起動した後、再度ダウンロードを試してください。Native hostの診断ログは `~/.cache/download-booster/native-host.log` に出力されます。接続が切れた場合、履歴にはFirefoxが返した具体的なエラー、またはこのログの確認先が表示されます。ログにはURLやダウンロード内容は記録しません。
