# agent-skills

[English](./README.md)

Claude Code のスキル（Agent Skills）を集めたリポジトリです。カテゴリごとに 1 つのプラグインとして、プラグインマーケットプレイスの形で配っています。

> このファイルは人間向けの説明です。Claude の動作に効くのは各スキルの `SKILL.md` で、`README.ja.md` は動作に影響しません（[言語の使い分け](#言語の使い分け)）。

## 導入方法

### Claude Code（おすすめ）: プラグインとして入れる

Claude Code のプロンプトで次を実行します。

```
/plugin marketplace add takumifukasawa/agent-skills
/plugin install meta@takumifukasawa-agent-skills
/plugin install gamedev@takumifukasawa-agent-skills
/plugin install blog@takumifukasawa-agent-skills
/plugin install security@takumifukasawa-agent-skills
/plugin install testing@takumifukasawa-agent-skills
/plugin install learn@takumifukasawa-agent-skills
/plugin install web@takumifukasawa-agent-skills
```

- 使いたいカテゴリだけ入れれば足ります。入れたら `/reload-plugins` を実行する（または新しいセッションを開く）と使えるようになります。
- プラグインのスキルは `/gamedev:mobile-audio-render` のように名前空間つきになりますが、ふだんどおり話しかけるだけでも `description` に応じて発火します。

**更新するとき**: `/plugin marketplace update takumifukasawa-agent-skills` のあと `/plugin update <プラグイン名>@takumifukasawa-agent-skills`。`/plugin` の画面でマーケットプレイスの自動更新を有効にしておけば手作業は要りません。`version` を付けていないので、コミットのたびに新しい版として扱われます。

**旧名 `takumi-agent-skills` で登録していた場合**は、いったん外して入れ直します。

```
/plugin marketplace remove takumi-agent-skills
/plugin marketplace add takumifukasawa/agent-skills
```

### Codex や、プラグインを使わないマシン: リンク / コピーで入れる

**同じ Claude のプロファイルでプラグインと併用しないでください。** 両方が読み込まれて、スキルが 2 つずつ並びます。

```bash
git clone https://github.com/takumifukasawa/agent-skills ~/dev/agent-skills
cd ~/dev/agent-skills && ./install.sh            # 全スキルを $CLAUDE_CONFIG_DIR/skills/（未設定なら ~/.claude/skills/）にフラットにリンク
DEST="/path/one /path/two" ./install.sh          # 複数の場所にリンク（2 つ目のプロファイルなど）
DEST="/personal" DEST_WORK="/work" ./install.sh  # DEST_WORK には scope: personal のスキルを入れない
```

リンク先は `install.sh` の隣の `.install.local.sh`（git 管理外）に `DEST="..."`・`DEST_WORK="..."` と書いておけば自動で読み込まれます。`DEST` には全スキルを、`DEST_WORK`（仕事用のプロファイル）には frontmatter に `metadata:` / `  scope: personal` が付いたスキルを除いて入れます。付いているのは、作業の内容を個人のアカウントや公開先へ持ち出すスキル（今は blog-review・session-transcript-excerpt・cosense-add）と、自分のマシンに送るスキル（qwen-delegate）です。実行のたびに、自分が張ったリンクのうち切れたものや不要になったものを外します。それ以外のものには触りません。Codex はプロファイルごとの `$CODEX_HOME/skills` と、全プロファイル共通の `~/.agents/skills` を読むので、プロファイルを分けるなら `$CODEX_HOME/skills` を指定します。

このリポジトリの git フック（`core.hooksPath .githooks`。`install.sh` が設定）が、main の作業ツリーで pull やブランチの切り替えをしたあとに `install.sh --quiet` を回すので、新しいスキルは手作業なしで入ります。worktree からは実行しません（worktree を消すとリンクが切れるので、スクリプトが止めます）。`install.ps1` はまだ `scope` を見ません。

Windows でも Git Bash から `install.sh` を動かせます（git フックも Git Bash で動きます）。symlink の代わりにディレクトリジャンクションを作るので、開発者モードも管理者権限も要らず、フックでプロファイルが自動で最新に保たれます。Git for Windows が入っているなら `install.ps1` よりこちらを使います。

clone せずにスキル 1 つだけコピーすることもできます（更新するときは同じコマンドをもう一度。パスにカテゴリが入る点に注意）。

```bash
npx degit takumifukasawa/agent-skills/meta/skill-creator "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/skill-creator"
```

**Windows（WSL を使わず PowerShell で Claude Code を動かす場合）**: `install.ps1` を使います。

```powershell
./install.ps1                           # 全スキルを %USERPROFILE%\.claude\skills\ にコピー
./install.ps1 -Link                     # コピーではなくリンク（編集がそのまま反映される）
./install.ps1 -Dest 'C:\one','C:\two'   # 複数の場所に入れる
```

- `-Dest` を渡さないときは、隣の `.install.local.ps1`（git 管理外。`$Dest = @('...', '...')` と書く）が読み込まれます。
- 既定は**コピー**なので、`git pull` やスキルを編集したあとにも実行し直します。`-Link` はディレクトリジャンクションを使い、管理者権限も開発者モードも要らず、ドライブをまたいでも動きます（作れなければシンボリックリンク、それも駄目ならコピーに切り替わります）。
- `スクリプトの実行が無効になっているため`（`UnauthorizedAccess`）と言われたら、`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` を一度実行するか、`powershell -ExecutionPolicy Bypass -File .\install.ps1` で実行します。
- WSL の中で動かしているなら Linux と同じく `./install.sh` を使います。

スキルはセッション開始時に読み込まれます。認識されないときは新しいセッションを開くか `/clear` してください。

## スキル一覧

スキル名のリンクは日本語の説明（`README.ja.md`）に飛びます。

### meta

| スキル | 内容 |
|---|---|
| [skill-creator](./meta/skill-creator/README.ja.md) | 規約に沿ったスキルを対話的に作る／既存のスキルを規約に合わせる |
| [retrospective-codify](./meta/retrospective-codify/README.ja.md) | セッション内の試行錯誤から、再利用できるスキルを取り出す |
| [double-check](./meta/double-check/README.ja.md) | 計画や実装を独立に導き直して、本当に正しいか検算する |
| [dev-preview](./meta/dev-preview/README.ja.md) | リポジトリの手順に従って今の作業ツリーの開発版を起動し、開いたものが本当にその作業ツリーのものか確かめる。止めるのは自分が起動したものだけ |
| [context-catchup](./meta/context-catchup/README.ja.md) | セッション冒頭に docs・メモリ・VCS から「現在地」を読み込んで要約する（agent-harness を入れていないリポジトリ向け） |
| [context-handoff](./meta/context-handoff/README.ja.md) | セッションを終える前に docs・メモリを最新にして、再開地点を残す（agent-harness を入れていないリポジトリ向け） |
| [agent-switch-handoff](./meta/agent-switch-handoff/README.ja.md) | 別のエージェントやマシン（Claude Code ↔ Codex）へ、貼り付けて使える引き継ぎ文で作業を渡す。受け取る側は実態と照合してから再開する |
| [send-to-session](./meta/send-to-session/README.ja.md) | 動いている別のセッション（Claude Code、Codex はクリップボード経由）に、それだけで動ける1通で状況の共有・作業の依頼・結果・「止まって」を送る。あとの動きは内容で決める |
| [summarize-answer](./meta/summarize-answer/README.ja.md) | 頼まれたときに、AI 自身の回答を3行ほどに要約する。結果・ユーザー待ちのこと・大事な注意を残し、足さない・弱めない |
| [git-sync-from-base](./meta/git-sync-from-base/README.ja.md) | ブランチ（または全 worktree、親から順に）を、切った元のブランチ（main とは限らない）に追従させる。親が squash マージされた場合も扱う。push や削除はしない |
| [git-finish-to-base](./meta/git-finish-to-base/README.ja.md) | ブランチを切った元のブランチに入れて終わらせる。先に取り込んで確認し、ローカルでマージするか、その base 宛ての PR を作る。push と削除は聞いてから |
| [parallel-worktree-task](./meta/parallel-worktree-task/README.ja.md) | 実装役のサブエージェントを 1 体ずつ別の git worktree で並列に動かし、守り付きで取り込んで片付ける（main 側が汚れていたら止める、競合時は残す） |
| [skill-candidates-from-logs](./meta/skill-candidates-from-logs/README.ja.md) | 過去のセッションのログから繰り返している処理（Bash コマンド、指示文の定型）を数え、スキルやスクリプトの候補を根拠付きで出す |
| [task-eta](./meta/task-eta/README.ja.md) | 裏で動いているバックグラウンドタスクの進捗と残り時間を確かめる |
| [qwen-delegate](./meta/qwen-delegate/README.ja.md) | 作業の一部を、手元の Ollama で動く qwen4 に任せる |
| [fable-review](./meta/fable-review/README.ja.md) | 計画・実装・文書などを Fable の subagent にチェックさせ、指摘を裏付けてから報告する |
| [orchestrator-model-split](./meta/orchestrator-model-split/README.ja.md) | 統括とサブエージェントでモデルを分ける設定と、既定が効かない場所 |

### blog

| スキル | 内容 |
|---|---|
| [blog-review](./blog/blog-review/README.ja.md) | Markdown のブログ記事を、内容・日本語の校正・媒体の書式の観点でレビューする |
| [session-transcript-excerpt](./blog/session-transcript-excerpt/README.ja.md) | 過去の Claude Code のセッションのログから、ある作品についてのやり取りを抜き出し、原文のまま引用してメイキング記事の素材にする。引用と漏洩の確認付き |

### cosense

| スキル | 内容 |
|---|---|
| [cosense-add](./cosense/cosense-add/README.ja.md) | 自分の Cosense に語や調べたことを 1 ページ入れる（既にあれば追記）。書式は Cosense 側のページを読んで従う。旧 vocab-add |

### gamedev

| スキル | 内容 |
|---|---|
| [game-icon-from-screenshot](./gamedev/game-icon-from-screenshot/README.ja.md) | 実際に動いているゲーム画面をスクショして、正方形のアプリアイコンを作る |
| [game-store-assets](./gamedev/game-store-assets/README.ja.md) | 実際のゲーム画面から、ストア用のスクショ・フィーチャーグラフィック・説明文を作る。アプリアイコンも含めて選べる選定ページ（Artifact）付き |
| [game-gameplay-video](./gamedev/game-gameplay-video/README.ja.md) | Web / canvas ゲームの実プレイ映像を録り、広告動画に仕上げる |
| [version-history-update](./gamedev/version-history-update/README.ja.md) | AB の variant・分析結果・配信表などから、版ごとの変更履歴を更新する |
| [mobile-audio-render](./gamedev/mobile-audio-render/README.ja.md) | 実機（特に Android Chrome）での音のぶつぶつと、three.js の描画の重さを切り分けて直す |
| [three-render-pitfalls](./gamedev/three-render-pitfalls/README.ja.md) | three.js の bloom（UnrealBloomPass）が細い光の周りでチカチカする件を `StableBloom` で直し、数字で測る。シェーダーの落とし穴の早見表付き |
| [verify-in-unity](./gamedev/verify-in-unity/README.ja.md) | Unity MCP で、実装した変更を AI 自身が Unity Editor 内で検証する |

### testing

| スキル | 内容 |
|---|---|
| [flaky-test-triage](./testing/flaky-test-triage/README.ja.md) | 全体実行・git hook・CI・負荷のあるときだけ落ちるテストを、負荷をかけて再現させてから直す（上限の引き上げや skip で逃げない） |
| [capture-result](./testing/capture-result/README.ja.md) | 見た目や音を作る・変える作業の結果を画像・動画・音声で撮り、変更前があれば並べて比べて、何が変わったか（意図しない変化も）を報告する |

### security

| スキル | 内容 |
|---|---|
| [leak-audit](./security/leak-audit/README.ja.md) | 公開前に、作業ツリーと git の全履歴からシークレットや社名などの非公開情報を探し、見つかったら掃除の段取り（履歴の書き換え、鍵のローテーション、コピーの回収）をする |

### learn

| スキル | 内容 |
|---|---|
| [learning-report](./learn/learning-report/README.ja.md) | 作ったものを勉強用のレポートにまとめる。画像・動画、仕組み、操作方法、ルックの作り方、作業中に聞いたことと確かめ直した答え。Markdown + assets をローカルのライブラリに置き、共通テーマの HTML で見る |
| [guided-walkthrough](./learn/guided-walkthrough/README.ja.md) | 作ったツール（Houdini の HDA、ノードネットワーク、シェーダーやレンダーパイプライン）を上流から 1 段階ずつ観察して学ぶ。選択するノード、見るもの、確かめるアトリビュート、パラメータ 1 つの実験、結果の予想、その理由（データ構造・流れ・数学・見た目への影響） |

### web

| スキル | 内容 |
|---|---|
| [tailscale-device-preview](./web/tailscale-device-preview/README.ja.md) | dev サーバーを空いているポートで起動し、Tailscale 経由で実機から開く。secure context が要るページ（WebGPU・カメラ・センサー）は Tailscale Serve の https で |

## リポジトリの構成

スキルはカテゴリのフォルダに分けて `<カテゴリ>/<スキル名>/` に置いています。カテゴリ 1 つが `.claude-plugin/marketplace.json` のプラグイン 1 つに当たります。

```
agent-skills/
├── .claude-plugin/marketplace.json   # カテゴリごとのプラグインと、そのスキル一覧
├── meta/
│   └── skill-creator/
│       ├── SKILL.md                  # Claude が読むもの（動作を決める）
│       └── README.ja.md              # 人間向けの日本語の説明
├── blog/
├── gamedev/
├── learn/
├── testing/
└── security/
```

カテゴリはこのリポジトリの整理用です。`install.sh` はスキルをフォルダ名のまま `<config dir>/skills/`（`$CLAUDE_CONFIG_DIR`、未設定なら `~/.claude`。ほかのプロファイルには `DEST`）にフラットにリンクするので、frontmatter の `name` はスキル自身のフォルダ名と同じにします（カテゴリの接頭辞は付けません）。

### 言語の使い分け

- **`SKILL.md` の本文と `references/` は英語でも日本語でもよい**。書きやすく直しやすい方で書きます。Claude はどちらでも同じように従えます。
- **`description` には、実際に話しかける言葉を入れる**。日本語の発火語（「〜して」など）も入れます。発火するかどうかは `description` だけで決まるので、本文の言語よりこちらが大事です。
- **`README.ja.md` は人間向けの日本語の入口**。全スキルのフォルダ（とこのリポジトリの直下）に置きます。Claude は読み込まないので、動作には影響しません。本文が日本語のスキルなら、要約と使いどころだけの短いもので足ります。スキルを変えたら一緒に直します。

## スキルの作り方

- **作る**: `skill-creator` スキルを呼びます（「スキルを作りたい」「この手順をスキルにして」など）。規約に沿った雛形を作ってくれます。
- **登録する**: `.claude-plugin/marketplace.json` の、そのカテゴリのプラグインの `skills` に追加し、`claude plugin validate .` で確かめます。
- **同梱ファイル**は `SKILL.md` から `${CLAUDE_SKILL_DIR}/scripts/...` の形で参照します。プラグインはこの checkout ではなく、キャッシュにコピーされたものから動くためです。
- **公開しても安全に保つ**: このリポジトリは公開です。エージェントは [AGENTS.md](./AGENTS.md) に従います。固有の名前は書かない、編集を終える前に `scripts/check-public.sh --all` と `scripts/check-skills.sh`（SKILL.md の書式）を回す、コミットは pre-commit フック経由（`git config core.hooksPath .githooks`。`install.sh` が設定）。会社・製品・ゲーム・ホストなどの固有名は、git 管理外の `.public-check.local` に 1 行 1 正規表現で書いておきます。
- **このリポジトリで試す**: `.claude/skills/` にシンボリックリンクを張ります（git 管理外）。例: `ln -snf ../../meta/skill-creator .claude/skills/skill-creator`

### スキルとは

自己完結したディレクトリと、1 枚の `SKILL.md` です。`SKILL.md` は「いつ」「どう動くか」を Claude に伝える指示書で、常に読まれているのは frontmatter の `description` だけ。本文は、そのスキルが関係ありそうなときに初めて読み込まれます。

```markdown
---
name: my-skill          # kebab-case。ディレクトリ名と一致させる
description: いつ使うスキルか（発火する言葉を具体的に）
---

# 本文（手順・ルール・知識。発火したときだけ読まれるので長くてもよい）
```

### 設計の方針

- **段階的に開示する** — (1) メタデータ（約 100 語）→ (2) 本文（500 行未満）→ (3) 同梱リソース（無制限）。重い内容ほど外側に置きます。
- **リソースの置き場所は標準に合わせる** — `scripts/`（実行するコード）/ `references/`（資料）/ `assets/`（テンプレート・画像）。
- **description は押しを強く** — 「いつ使うか」を具体的に書きます。発火するかどうかはこれだけで決まります。
- 本文では、`ALWAYS` / `NEVER` で縛るより、その手順が**なぜ**大事かを説明します。

## 参考

- [anthropics/skills](https://github.com/anthropics/skills) — 公式のスキル集と仕様（`spec/`）、テンプレート（`template/`）。このリポジトリの規約はこれに従っています。
- [mizchi/skills](https://github.com/mizchi/skills) — APM で配られているコミュニティのスキル集。

## ライセンス

[MIT](./LICENSE)
