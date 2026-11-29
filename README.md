# VITAL CARD
## 概要
- 災害時に家族や友達の安否を確認できるアプリ
- ONE PIECE の VIVRECARD からインスピレーションを受けたアプリ

## 機能
- カードの交換機能
- お互いのカードの位置情報機能
- 命の状態に合わせてカードが燃えていく機能

## アーキテクチャー

### 技術スタック
| 層 | 採用 | 理由 |
|---|---|---|
| バックエンド | FastAPI（Python） | 開発者が慣れた言語で、記述量が少ない |
| 画面 | Jinja2 テンプレート＋素の JS／CSS | ビルド不要。JS は Geolocation・ポーリング・燃焼アニメーションに最小限だけ使う |
| DB | Supabase の PostgreSQL＋SQLAlchemy | 無料・カード登録不要。サーバーレスでもデータが残る。ローカルは SQLite で開発できる |
| ホスティング | Vercel Hobby | 無料・カード登録不要。Python 対応、HTTPS 自動、GitHub への push で自動デプロイされる。上限を超えても課金されず停止する |
| リアルタイム更新 | 10 秒ごとのポーリング | WebSocket はサーバーレスと相性が悪いため。ハッカソンの規模なら十分である |
| 地図 | Leaflet＋OpenStreetMap | 無料で、従量課金がない |
| 認証 | ログインなし（推測不能なトークン方式）＋管理画面は別パスワード | 後述。サイト全体の Basic 認証は使い勝手のため #26 で外した |

```
スマホのブラウザ ──HTTPS──▶ Vercel（FastAPI＋Jinja2） ──▶ Supabase（PostgreSQL）
      │                         ▲
      └─ 10 秒ごとにポーリング ──┘
```

### ログインなしの仕組み
- カード発行時に、サーバーが `secrets.token_urlsafe` で 128bit 以上の乱数を 2 つ作る
  - **公開 ID**：共有 URL に入れる。知っている人はカードを「見る」ことだけできる
  - **持ち主トークン**：発行した端末のブラウザ（Cookie）にだけ保存する。生存報告など「更新」にはこれが必須である。DB にはハッシュ値で保存する
- 弱点
  - 端末を変える、または Cookie を消すとカードを引き継げない（必要になればログイン機能を後から足す）
  - 共有 URL が漏れると、カードの状態と位置を見られる

### 攻撃への備え
| 脅威 | 対策 |
|---|---|
| ID の総当たり | 128bit 以上の乱数を使う。AI を使っても当てられない |
| Bot による大量アクセス・カードの大量作成 | `robots.txt` と `X-Robots-Tag: noindex` でクローラーを拒否し、Vercel の AI Bot ブロックを有効化する。必要なら Vercel Firewall で `POST /cards` にレート制限をかける。無料枠なので最悪でも停止するだけで課金されない |
| 管理画面の乗っ取り | 長いランダムパスワードを環境変数で持つ。管理画面の URL はどこからもリンクしない |
| なりすまし更新 | 持ち主トークンがない更新リクエストは 403 で拒否する |
| 秘密情報の流出 | DB 接続文字列やパスワードは Vercel の環境変数に置き、リポジトリには入れない（`.env` は `.gitignore` に入れる） |

### 命の状態（燃焼度）
- 生存報告では、元気度（0〜100、1 刻み）と状態のコメント（任意）を本人が申告する
- 平常時は、報告した元気度をそのまま表示する
- 管理者が管理画面で災害状態にすると、`max(災害発生時刻, 最終生存報告時刻)` からの経過時間に応じて、報告した元気度から減っていき、カードが燃えていく
- 次の生存報告で、報告した元気度に戻る
- 減り方：`BURN_INTERVAL_MINUTES`（既定 360 分）ごとに 25 ずつ減り、0 で止まる。100 から報告がなければ 24 時間で 0 になる
- 見た目：カード自体が燃えていく（100〜76 無傷／75〜51 縁が焦げる／50〜26 上半分が燃え落ちる／25〜1 燃えかすだけ残る／0 灰）。名前・元気度・コメントはカードの下に表示する（`app/burn.py`・`style.css`）
- 断面：燃え落ちた上辺は「黒い炭 → 赤く残る火 → 焦げ茶 → 紙」の順に変わる。同じギザギザの多角形を 3 層（炭・火・紙）少しずつずらして重ねて表現する
- デザイン：白に近い無地の背景・システムのゴシック体・細い罫線のミニマムな構成にし、色は強調用の赤 1 色に絞る。カードの文字だけ欧文セリフ体（Cormorant Garamond）を使う
- 演出：焦げた段階はくすぶり、燃えている段階は縁の炎がゆらめいて火の粉が舞い、灰からは煙が立つ。前回見たときより燃え進んでいたら、前回の形から燃え落ちる（`static/burn.js`。前回の段階は端末の localStorage に保存）。OS の「視差効果を減らす」設定ではアニメーションを止める
- 将来は地震情報 API で災害状態を自動で切り替える

### データモデル（初期案）
| テーブル | カラム | 役割 |
|---|---|---|
| `cards` | public_id／owner_token_hash／name／vitality（元気度 0〜100）／comment／last_seen_at／lat／lng／located_at | カード本体 |
| `card_links` | holder_card_id／held_card_id／created_at | 誰がどのカードを持っているか（交換すると双方向に 2 行できる） |
| `disaster_state` | active／started_at（1 行だけ） | アプリ全体の災害状態 |

## ディレクトリ構造

```
vital_card/
├── api/index.py        # Vercel のエントリポイント（app を読み込むだけ）
├── app/
│   ├── main.py         # FastAPI アプリ・ルーティング
│   ├── db.py           # DB 接続
│   ├── models.py       # テーブル定義
│   ├── web.py          # テンプレート・DB セッションなど画面の共通部品
│   ├── owner.py        # 持ち主トークンの Cookie から自分のカードを特定する
│   ├── exchange.py     # カード交換（共有 URL の表示・受け取り）
│   ├── admin.py        # 管理画面（災害状態の切り替え）
│   ├── disaster.py     # 災害状態の取得・発生・解除
│   ├── security.py     # noindex ヘッダー・持ち主トークン・管理者認証
│   ├── burn.py         # 燃焼度の計算
│   ├── geo.py          # 2 地点間の距離と方角
│   ├── templates/      # Jinja2 テンプレート
│   └── static/         # CSS・JS（燃え落ちる演出の burn.js）・robots.txt
├── tests/
├── requirements.txt    # 本番の依存（Vercel が読む）
├── requirements-dev.txt # 開発用の依存（テスト・ローカルサーバー）
├── .python-version     # Python 3.12
├── vercel.json
├── .env.example        # 環境変数のひな形（実際の値は入れない）
└── README.md
```

## 開発

### セットアップ
```sh
uv venv --python 3.12
uv pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env   # 必要なら値を入れる
```

### ローカル起動
```sh
.venv/bin/uvicorn api.index:app --reload
```

### テスト
```sh
.venv/bin/python -m pytest
```

## デプロイ（Vercel）
1. Vercel に Hobby プランで登録する（クレジットカードは登録しない）
2. 「Add New → Project」で GitHub の `Sooohei/vital_card` をインポートする（Framework Preset は Other）
3. Environment Variables に、Supabase の接続文字列を `DATABASE_URL`、管理画面のパスワードを `ADMIN_PASSWORD` として設定する（パスワードは `python3 -c "import secrets; print(secrets.token_urlsafe(24))"` で生成する）
4. Firewall で AI Bot のブロックを有効にする
5. 以後は main への push で自動デプロイされる
6. ハッカソン後はプロジェクトを削除する

## DB（Supabase）
1. Supabase に Free プランで登録し、プロジェクトを作る（クレジットカードは登録しない。Region は Tokyo）
2. プロジェクト画面の **Connect** から **Transaction pooler** の接続文字列（ポート 6543）をコピーし、`[YOUR-PASSWORD]` をプロジェクト作成時の DB パスワードに置き換える
3. Vercel の Environment Variables に `DATABASE_URL` として設定し、Redeploy する
4. テーブルは初回アクセス時に自動で作られる（`Base.metadata.create_all`）。モデルに列を足した場合は既存テーブルにも列を追加する（列の削除・型変更は手動）
- サーバーレスでは関数ごとに接続を張り直すため、接続は Supabase の pooler に任せる（`app/db.py`）
- Free プランは 1 週間アクセスがないと一時停止する。止まった場合は Supabase の画面から再開する

## 管理画面
- URL は `/admin`。一般画面からはリンクしない
- `ADMIN_PASSWORD` でログインする。未設定なら管理画面は 404 になる
- ログインすると、署名入りの管理者 Cookie（HttpOnly・SameSite=Strict・12 時間）が発行される。パスワードを変えると発行済みの Cookie は無効になる
- 「災害発生にする」で災害状態（発生時刻）を記録し、一般画面に「災害発生中：生存報告をしてください」バナーを出す。「災害状態を解除する」で平常時に戻す

## カード交換
- トップ画面に自分の共有 URL（`/c/{公開 ID}`）を表示する。スマホでは共有メニュー（LINE・メールなど）、PC ではクリップボードへのコピーで送る
- 共有 URL を開いた人は、カードを見ることだけできる（生存報告はできない）
- 自分のカードを持っている人は「このカードを受け取る」で手持ちに追加できる。交換なので、相手の手持ちにも自分のカードが入る
- 共有 URL を知っている人は状態を見られるため、信頼できる人にだけ送る
- トップ画面の「持っているカード」に、交換したカードを現在の元気度が低い（危ない）順に並べる。燃え具合のミニカード・元気度・コメント・最終更新を表示し、押すと相手のカードページを開く

## 位置情報
- 生存報告のとき、「位置情報も送る」にチェックがあればブラウザの Geolocation API で位置を取得して一緒に送る（HTTPS か localhost でのみ動く）
- 位置を許可しなかった・取得に失敗した場合は位置なしで報告し、前回の位置を残す
- 手持ちカード一覧には、自分から見た相手の方角（8 方位と矢印）と距離を出す（両方の位置があるときだけ）
- 相手のカードページには Leaflet＋OpenStreetMap の地図で相手と自分の位置を出す
- 方角は北を基準にした向きで、スマホの向き（コンパス）には連動しない
