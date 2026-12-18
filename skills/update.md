# 更新手順
- 自動: GitHub Actions が平日7:47・11:47(JST)に build.py を実行し Pages に公開
- 手動: GitHub の Actions タブ →「日経ダッシュボード更新」→ Run workflow
- 関心分野の変更: notebooks/build.py の TOPICS を編集して main に push（push でも再公開される）
- ローカル確認: python3 notebooks/build.py outbox/index.html
