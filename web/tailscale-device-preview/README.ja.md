# tailscale-device-preview

手元の dev サーバーを空いているポートで起動し、Tailscale 経由で実機（スマホ・別の PC）から開けるようにするスキルです。WebGPU・カメラ・モーションセンサーのように secure context が要るページは、Tailscale Serve の https を前に置きます。

> このファイルは人間向けの説明です。Claude が実際に読むのは [SKILL.md](./SKILL.md)（英語）で、動作はそちらで決まります。

## こんなときに使う
- 「local で確認したい」「実機で見たい」「iPhone で開きたい」「tailscale の url ほしい」
- 「同じ wifi で開けない」「プレビューを止めて」

## やること
1. **空いているポートを探す**（`scripts/free-port.sh`）。他のプロジェクトが使っているポートのプロセスは止めません。
2. **dev サーバーを起動する**: `--host` を付け、ポートは固定します（埋まっていたら別のポートにずれずに落ちる設定）。
3. **http か https かを選ぶ**: 普通のページは tailnet の http で開けます。secure context が要るページは `tailscale serve --bg --https=8443` を前に置きます。
4. **URL を渡す**: マシン名は `scripts/ts-name.sh` で取ります。チャットで渡すだけにし、コミットするファイルには書きません。
5. **止める**: 止めるのは自分が起動したものだけです。`serve reset` は使いません。

## 前提
- このマシンと実機が、同じ tailnet に Tailscale でつながっていること。
- macOS か Linux（`lsof`、`jq`）。
- 初めて Serve を使うときは、tailnet の管理画面で Serve を有効にする必要があります。

## 同梱ファイル
- `scripts/free-port.sh` — 範囲の中で空いている最初のポートを出す
- `scripts/ts-name.sh` — tailscale の CLI のパスと MagicDNS 名を出す
