---
name: mobile-audio-render
description: "実機のスマホ（特に Android Chrome）で起きる Web Audio のぶつぶつ・プチッという音・クリック音・音割れ・途切れ・音量不足と、それを巻き込む重い描画（three.js の解像度、antialias、ポストプロセス）を突き止めて直す。オーディオスレッドのアンダーランと音作りによるプチッを見分け、コードを順に確認する。推測で試すのではなく USB でつないだスマホのオーディオスレッドを記録して（adb + CDP tracing）締め切りに間に合わなかった回数を数える。Web Audio のコードを書くときや低スペック端末向けに three.js のレンダラを設定するときのレビュー用チェックリストにもなる。ユーザーが「音がぶつぶつする」「たまにブツっとなる」「ぷちっと鳴る」「音が割れる」「ビリつく」「音が途切れる」「音が小さい」「Android だけ音がおかしい」「低スペック端末で重い」「かくつく」「解像度を下げたい」「antialias どうする」、または「audio crackles on Android」「audio glitches」「game is slow on low-end phones」と言ったときに使う。"
compatibility: Web Audio API を使う Web ゲーム（エンジンは問わない）。実機トレースには USB デバッグを有効にした Android 端末、adb（brew install android-platform-tools）、Node 22 以上（グローバルの WebSocket）、python3 が必要。ラウドネス確認には ffmpeg が必要。
---

# 実機での音のぶつぶつと描画コスト

PC や iPhone では問題なく、Android Chrome でだけ崩れることが多い。**推測した設定の URL をユーザーに実機で何度も試させない**。往復ばかり増えて外れが多かった。まずどの種類の問題かを見分ける（手順 1）。それで決まらなければスマホを USB でつなぎ、オーディオスレッドを記録する（手順 3）。1 回の記録で答えが出る。

- 事実・数値・理由: `references/webaudio-crackle.md`（音）、`references/render-cost.md`（three.js）
- `scripts/` のツール:
  - `trace.mjs`: スマホの Chrome でオーディオスレッドを記録する
  - `analyze.py`: 記録を集計する
  - `audio-test.html`: 描画なし・音だけのテストページ

## 1. 種類を見分ける

| どう聞こえるか | 種類 | 次 |
|---|---|---|
| 不規則なぶつぶつで、遊ぶ時間や忙しい場面とともに増える。最悪は数秒の無音 | アンダーラン: オーディオスレッドが締め切りに間に合わない（48 kHz で 128 frames = 2.7 ms） | 2、次に 3 |
| 決まった瞬間のプチッやクリック: ノートの立ち上がり、小節頭、コードチェンジ。PC で録音しても入っている | 音作り | 4 |
| 音量を上げたときだけ低音や小節頭がビリつく。iPhone では問題ない | ミックス全体が小さすぎる（小型スピーカーの限界） | 4 の最後の行 |
| フレームがかくつき、音も一緒に崩れる | 描画が重すぎる（オーディオスレッドも圧迫する） | 5 |

## 2. アンダーラン: まずコードを確認する（可能性の高い順）

1. **鳴り終わったノートが接続されたまま。** ノートごとの `GainNode` / `BiquadFilterNode` / 送りのゲインが、ソースが止まった後もマスターやリバーブのバスにつながっている。Chrome は JS の GC まで処理を続けるので、render 時間が遊ぶ時間とともに伸びる。ソースの `ended` でそれらすべてを `disconnect()` する。これが一番効いた（あるステージで締め切り落ちが 8097 から 511 に）。
2. **`latencyHint`。** 既定の `"interactive"` は 128 frames（約 3 ms）ずつ render し、余裕がない。`new AudioContext({latencyHint: "balanced"})` で 20 ms になった（511 から 41）。`"playback"` が常に良いとは限らず、ある端末では悪化した。実機で回数を比べる。実際の値は `ctx.baseLatency` で確認する。音は約 30 ms 遅れて出るので、タップへの即時の反応が大事なら耳でも確かめる。
3. **毎フレーム同じ値のオートメーションを送っている**（update ループ内の `setTargetAtTime`）。目標値が変わったときだけ送る。
4. **同じ瞬間に大量のノートを鳴らしている**（クリア時のファンファーレなど）。ノートを減らすか、数十 ms ずつずらす。
5. **鳴らない回路**（ゲイン 0 のノイズ源やリバーブ）。作らない。
6. **描画が重すぎる**（手順 5）。描画オフのスイッチ（例: `?render=0`）を作り、オートプレイで動かして比べる。

## 3. アンダーラン: 実機で記録する

1. スマホで「開発者向けオプション」を開き、USB デバッグをオンにする。データ通信できるケーブルを使う。Mac に何も見えなければ充電専用ケーブルの可能性が高い（`ioreg -p IOUSB`）。
2. `adb devices` に端末が出たら `adb forward tcp:9222 localabstract:chrome_devtools_remote` を実行し、スマホで Chrome を開く。
3. 記録して集計する:

   ```sh
   node ${CLAUDE_SKILL_DIR}/scripts/trace.mjs "http://<PC LAN IP>:<port>/?<conditions>&v=$RANDOM" out.json 60
   python3 ${CLAUDE_SKILL_DIR}/scripts/analyze.py out.json
   ```

   - `TRACE_UNTIL='<クリア時に true になる JS 式>'` で早めに止める。
   - `TRACE_TAP=x,y` で最初のタップ位置を変える。
   - 開発ビルドでコンテキストを `window.__audioContext` として公開すると latency が表示される。
   - 記録中に誰もゲームを操作できないなら、ゲームのオートプレイと組み合わせる。
4. 読み方:
   - **missed per second** が時間とともに増える: 2.1 を疑う。ある瞬間だけ跳ねる: そこで始まるものを見る（2.4）。
   - **render dur**: 128 frames で 2.7 ms を超えると音が途切れる。
   - **args**（`frames`）: Chrome が実際に使っているバッファサイズ。
5. 比べ方:
   - 各条件を URL クエリ（`?latency=` `?reverb=` `?render=0` `?msaa=` `?ratio=`）にして、リビルドなしで A/B する。
   - スマホは熱くなると遅くなる。計測の間は約 45 秒空け、順番を入れ替えて確認する。
   - `disabled-by-default-webaudio.audionode` は絶対に付けない。それ自体でぶつぶつが起きるほど重い。
   - `adb shell input tap` は絶対に使わない。前面にある別のアプリを押してしまう。`trace.mjs` は CDP 経由でページをタップする。
6. 端末やブラウザのせいかを切り分けるには、`scripts/audio-test.html` を実機で開く（音だけ・描画なし）。音を切り替えるときはフェードイン・フェードアウトする。しないと切り替え自体がクリック音になる。

## 4. 音作り: 早見表

締め切り落ちが 0 なのに聞こえるとき。詳細は `references/webaudio-crackle.md` の "Pops that are not underruns" の節。

| 聞こえるもの | 見るところ |
|---|---|
| ノートの始まりや終わりのクリック | ランプは 0.0001 から始める。attack は 10〜15 ms 以上。ゲインが下がってから止める |
| コードや音色の切り替えでのプチッ | `cancelScheduledValues` の直後の `setValueAtTime(param.value, t)` で値が飛ぶ（`cancelAndHoldAtTime` を使う） |
| 低音が裂けて聞こえる | コンプレッサーの `attack` が速すぎる。約 10 ms に |
| キックの後にざらついた低音の尾 | 低音のドラムをノイズで作ったコンボルバーリバーブに送っている |
| 静かな曲で拍ごとに「チッチッ」 | attack が数 ms のとても明るいノイズのハイハット |
| 音量を上げるとビリつく | 全体のラウドネス。録音して `ffmpeg -i rec.webm -af ebur128=peak=true -f null -` を実行する。約 -15 LUFS、ピーク -1 dBFS 未満を目指す。マスターチェーン: 約 110 Hz のハイパス、コンプレッサー、メイクアップゲイン、リミッターの順 |

方法: 遊びながらマスター出力を録音する（`MediaStreamAudioDestinationNode` + `MediaRecorder`）。波形を拡大して値の飛びを探す。その瞬間を、そのとき鳴らし始めたノートのログと突き合わせる。

## 5. 描画が重すぎる（three.js）

1. **ポストプロセス（EffectComposer）があるなら canvas を `antialias: false` にする。** シーンは composer の render target に描かれるので、canvas の MSAA は全画面の quad 1 枚を滑らかにするだけになる。
2. **pixel ratio を制限する**（`setPixelRatio`）。1.5 程度に。描くピクセル数はその 2 乗で増える。
3. **render target の MSAA**（`samples`）と **bloom の解像度** を URL クエリで下げられるようにする。bloom を半分の解像度にすると細い光のちらつきが増える（bloom のちらつき自体は `three-render-pitfalls` スキル）。
4. `preserveDrawingBuffer: true` にしない。
5. 目視でなく計測で判断する: 同じ入力を自動で再生し、フレーム時間かオーディオの締め切り落ち（手順 3）を比べる。

## 6. 直したら

実機の数値（修正前後の回数、端末、条件）をプロジェクトの docs に書き、次の人が同じ調査をやり直さなくて済むようにする。ゲームに依存しない新しい知見は、このスキルの `references/` に追加する。
