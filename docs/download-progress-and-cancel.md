# ダウンロードが「接続中」のまま進まない場合

FirefoxがNative Messagingホストを起動した後も進捗通知が届かない場合、ホストの応答待ちが発生している可能性があります。最新版では初期応答が30秒ない場合に履歴へエラーを表示し、Windowsの診断ログは `%LOCALAPPDATA%\Download-Booster\logs\native-host.log` に出力します。

Windowsではインストーラーを再実行後、Firefoxを完全終了して再起動してください。キャンセルはポップアップの **CANCEL** ボタンから行えます。キャンセル後、現在のHTTP読み取りがタイムアウトするまで最大約10秒かかる場合があります。
