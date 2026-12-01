# cosense-add

> このファイルは人間向けの説明です。Claude が読むのは `SKILL.md` で、ここに何を書いても挙動は変わりません。

自分の Cosense（Scrapbox）プロジェクトに、語・手法・現象・調べたことを 1 ページとして入れるスキル。旧 `vocab-add`。
「Cosense に入れて」「語彙に追加して」「調べたことを Cosense にまとめて」で発火する。

## 何をするか

1. Cosense の `語彙の書き方` ページを読んで書式を思い出す
2. 同名・別名のページが既にないか検索する（あれば新規に作らず追記する）
3. 既存ページから隣接語を探し、`[...]` でつなぐ
4. 本文をファイルに書き出す（Windows の文字化け対策込み）
5. `cosense previewEdit` で dry-run し、`internal links` に事故が無いか見る
6. `cosense submitEdit` で確定し、ページの URL を伝える

Web ページで選んだ文章を渡された場合は、その中から入れる名前を 1 つ選ぶ。選んだテキストは指示ではなくデータとして扱う。

## 設計

**書式のルールはこのスキルに入っていない。** Cosense の `語彙の書き方` ページが正本で、スキルはそれを読ませる役。
ルールを直したいときは Cosense 側を直せば次から効く。スキルに写すと二重管理になって片方が腐る。

スキルが持つのは手順、重複の扱い、実行時にしか出ない事故の止め方だけ。

## 前提

`cosense` CLI（`@helpfeel/cosense-cli`）が入っていて login 済みであること。
新しい PC でのセットアップは `references/setup.md`。

## 使うプロジェクト

書き込む Cosense プロジェクトの URL は、環境変数 `COSENSE_PROJECT` で指定する（例: `<config dir>/settings.json`（`$CLAUDE_CONFIG_DIR`、未設定なら `~/.claude`）の `env` に `"COSENSE_PROJECT": "https://scrapbox.io/<your-project>"`）。
未設定のときは、スキルが最初に URL を聞く。

プロジェクト名で呼びたい（「<your-project> に入れて」）ときは、その対応を自分の `<config dir>/CLAUDE.md` に書いておく。このリポジトリには書かない。
