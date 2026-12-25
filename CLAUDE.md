# 日経ダッシュボード
会社PCのブラウザで見る、関心分野だけの日経見出しダッシュボード。
## 工程
1. 取得: notebooks/build.py が日経RSS(assets.wor.jp)4本を取得
2. 選別: 関心分野の重みで採点（USER.md）
3. 生成: outbox/index.html を書き出す。選別した記事は data/history.json に90日分貯め、「過去のピックアップ」に表示
4. 公開: GitHub Actions（.github/workflows/update.yml）が平日7:47・11:47に実行し GitHub Pages へ
## ルール
- 元データは上書き・削除しない。承認前に archive へ移さない。
- 手順の詳細は skills/update.md
