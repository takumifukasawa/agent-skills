---
name: qwen-delegate
description: 作業の一部を、手元の Ollama で動く qwen4 に任せて結果を受け取る。ユーザーが qwen4 やローカル LLM を使うよう頼んだときだけ使う。発火例 - 「これは qwen4 にやらせて」「qwen に任せて」「qwen4 で要約して」「qwen4 にも聞いてみて」「ローカル LLM でやって」「delegate this to qwen」「use the local LLM」。頼まれていないのに、通常の subagent の代わりに使わない。
metadata:
  scope: personal
---

# qwen-delegate — ローカルの qwen4 に作業を任せる

標準の subagent は接続先がメインと同じなので、メインが Claude のときはローカルのモデルを使えない。代わりに、Ollama につないだ別の Claude Code を `scripts/qwen-run.sh` で起動する。

## 手順

1. 依頼文を書く。qwen4 はこの会話を知らないので、目的、対象ファイルの絶対パス、欲しい出力の形を含める。1 回に 1 つの作業にする
2. このスキルのフォルダにある `scripts/qwen-run.sh` を実行する（Windows では Git Bash で）。時間がかかるので、短い依頼以外は `run_in_background: true` で動かす

   ```sh
   <このスキルのフォルダ>/scripts/qwen-run.sh --dir <作業フォルダ> "<依頼文>"
   ```

   - 既定は読み取りだけ。ファイルを編集させるのは、ユーザーが変更を頼んでいるときだけにし、`--edit` を付ける
   - 同時に複数動かさない。1 台の PC で処理するので速くならない
3. 結果を自分で確かめる。事実は元のファイルと照合し、`--edit` のときは diff を見て、プロジェクトの検査を自分で実行する
4. qwen4 の答えと、自分で確かめたこと・直したことを分けて報告する

## 設定ファイル（マシンごとに 1 回）

`~/.config/qwen-delegate/settings.json` に置く（別の場所なら環境変数 `QWEN_DELEGATE_SETTINGS` で指定）。ホスト名を含むので、リポジトリに入れない。

```json
{
  "model": "<ollama list に出るモデル名>",
  "env": {
    "ANTHROPIC_BASE_URL": "http://localhost:11434",
    "ANTHROPIC_AUTH_TOKEN": "ollama",
    "ANTHROPIC_DEFAULT_HAIKU_MODEL": "<同じモデル名>",
    "CLAUDE_CODE_SUBAGENT_MODEL": "<同じモデル名>",
    "CLAUDE_CODE_MAX_CONTEXT_TOKENS": "65536"
  }
}
```

- Ollama が別の PC にあるときは、`localhost` をその PC のホスト名に変える。依頼文と読んだファイルの内容はその PC に送られる
- ファイルが無いときは終了コード 2 で止まる。値を推測して作らず、接続先とモデル名をユーザーに聞く

## 制約

- 使えるコンテキストは `CLAUDE_CODE_MAX_CONTEXT_TOKENS` まで。大きなファイルは範囲を指定するか、分けて頼む
- qwen4 には Bash と MCP を渡していない。コマンドの結果が要るときは、先に自分で実行して依頼文に含める
- 終了コード 3 は Ollama に接続できないとき。PC の電源と Ollama の起動の確認をユーザーに頼む。黙って別のモデルで済ませない
