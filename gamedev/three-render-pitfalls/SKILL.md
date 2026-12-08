---
name: three-render-pitfalls
description: "three.js の描画で起きる見た目の不具合を切り分けて直す。細いものや小さな明るいものが動くたびに周りの bloom（UnrealBloomPass）がチラチラする件と、シェーダーの落とし穴（同じ名前の共有 uniform に上書きされて uniform が効かない、折り返しの継ぎ目で背景がパッと消える・出る、一部の GPU で負の数の pow() により真っ黒になる、細い点や線がちらつく）を扱う。そのまま差し込める StableBloom クラス（平均化した bright pass と時間方向のならし）と、チカチカを数字で測る方法が付く。bloom やカスタムシェーダーをすでに使っているプロジェクト専用で、bloom を入れることは勧めない。ユーザーが「bloom がチカチカする / ちらつく / 光がチラチラする / 細い線が瞬く / 点がちらつく / シェーダーで真っ黒になる / 一部の端末だけ黒い / uniform が効かない / 背景がパッと消える・出る / 継ぎ目が見える」、または「bloom flickers」「UnrealBloomPass shimmer」「thin lines flicker」「shader renders black on some devices」「uniform not updating」と言ったときに使う。"
compatibility: bloom の部分は three.js の EffectComposer と UnrealBloomPass（three/examples/jsm）が前提。計測には実機の GPU 上で、ヘッドありかハードウェア描画のブラウザ（Playwright など）が要る。
---

# three.js の描画の落とし穴：bloom のチカチカとシェーダーの罠

bloom やカスタムシェーダーを**すでに**使っているプロジェクト向けの知識。bloom を入れることを勧める内容はない。bloom が無いプロジェクトでは、シェーダーの節だけが当てはまる。

- 事実・原因・数値: `references/bloom-flicker.md`、`references/shader-pitfalls.md`
- そのまま差し込める対策: `scripts/StableBloom.ts`（TypeScript、three.js のみに依存、エンジンを問わない）
- 低スペックのスマホでの描画の重さ（解像度、antialias、MSAA、bloom の解像度）は
  このスキルではなく `mobile-audio-render` スキルで扱う。

## 1. 種類を見分ける

| 見えるもの | 種類 | 次へ |
|---|---|---|
| 細い・小さな明るいものの周りの bloom が、動くとチラチラする。bloom を切るか強さを 0 にすると消える | bloom のチカチカ | 2 |
| bloom を切っても細い点や線が瞬く | 形が細すぎる | `references/shader-pitfalls.md` の最後の節 |
| 一部の端末だけ画面全体か一部が真っ黒 | 負の数の `pow`（NaN） | 4 |
| uniform が効かない、または勝手に変わる | uniform 名の衝突 | 4 |
| カメラが動くと背景の要素がパッと出る・消える | 折り返しの継ぎ目 | 4 |

## 2. bloom のチカチカ：この順に直す

まず bloom が原因か確かめる。bloom を切り、次に強さを 0 にする。それでもチラチラが残るなら、bloom ではなく形（細すぎる）が原因。

1. **パスに描画バッファと同じ解像度を渡す**（半分ではなく `width * pixelRatio`）。
   半分の解像度だと処理が画面の 4 分の 1 から始まり、ゆれが倍以上になる。
2. **1 点だけ読む bright pass を平均化したものに差し替え**、**しきい値の幅を広げる**
   （`smoothWidth` を 0.3 程度に。標準の 0.01 はほぼ切り替え）。`StableBloom` が両方を行う。
3. 合成した bloom の**時間方向のならし**（`StableBloom.temporalMix`、0.5〜0.7）。
   これはタダではない。速く動く小さな明るいものが尾を引く。そうしたものをくっきり保つ必要があれば
   0 にし、どちらを優先すべきかはっきりしないときはユーザーに聞く。
4. **明るさに上限を設ける**（しきい値の 2〜3 倍程度）。光らせたいものには代わりに柔らかい加算のハローを足す。
5. 点と線に**最小サイズ**を持たせ（例: 2 px / 1.5 px）、それより細い分は面積に応じて暗くする。

`StableBloom` の使い方: `${CLAUDE_SKILL_DIR}/scripts/StableBloom.ts` をプロジェクトにコピーし
（import するのは `three` だけ）、次のようにする:

```ts
const stable = new StableBloom(bloomPass);          // bloomPass is in the EffectComposer
stable.setSourceSize(w * pixelRatio, h * pixelRatio); // once, and on every resize
// each frame:
stable.beforeRender();
composer.render();
stable.afterRender(renderer);
```

このクラスはパス自身の合成シェーダーを書き換える。three.js の更新でその行が変わると
`StableBloom: UnrealBloomPass composite shader changed` をログに出し、時間方向のならしは無効になる。
そのときは書き換え対象の文字列を新しい `UnrealBloomPass.js` と照らし合わせて確認し直す。

低スペックのスマホでは、フル解像度の bloom と追加の読み込みが GPU 時間を使う。フレームの予算が厳しいなら、
推測せず実機で比べる（`mobile-audio-render` を参照）。

## 3. 目で判断せず数字で測る

チカチカを目で見て判断すると堂々巡りになる。実機の GPU で動きを十分遅くし、光っている範囲の
平均の明るさを毎フレーム記録して、2 階差分の絶対値の平均をチラつきの値とする。条件は順番を入れ替えて
比べる。手順、落とし穴、数値つきの例: `references/bloom-flicker.md` の「計測」。

## 4. シェーダーの落とし穴：早見表

| 症状 | 対処 |
|---|---|
| uniform が効かない / 勝手に変わる | `{...own, ...shared}` では同じ名前の共有 uniform が勝つ。重複した名前を探す。共有している名前の一覧を持っておく |
| 一部の端末だけ黒い | `pow(max(x, 0.0), y)`。`sin` などは 0 のはずのところでわずかに負になる |
| 折り返す範囲の端でパッと出る | 折り返す**すべての**軸で継ぎ目の近くをフェードする。範囲は一番遠い要素が見せる範囲より広くする |
| 細い点・線が瞬く | 最小サイズを持たせ、面積の比で暗くする |

詳細と理由: `references/shader-pitfalls.md`。

## 5. 直したあと

条件と数値（直す前と後のチラつきの値、選んだ設定、時間方向のならしの値とその理由）をプロジェクトの docs に書く。
プロジェクトに依らない新しい知見は、このスキルの `references/` に加える。
