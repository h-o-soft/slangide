# 見本のプログラム

配布 zip の `SLANGIDE` フォルダに入っている見本です（ソースのリポジトリでは `samples/` にあります）。SD カードの好きなフォルダ（はじめは `C:/SLANGIDE/`）に置き、EXTEND L で開いて EXTEND R で走らせます。EXTEND W で NEX にすれば、ブラウザから起動できます。

見本のソースのコメントは英語です（IDE の画面の字が ASCII だけのため）。

並びは [README.md](README.md) の「次にやること」と同じ順です。

## 1. 基本

| ファイル | 内容 | 操作 |
|---|---|---|
| `HELLO.SL` | `PRINT`、`FOR`、`LOCATE`、キー待ち。IDE と NEX の基本の流れ | キーで終わる |
| `STARS.SL` | 配列、固定小数点（8.8）の動き、`RND`、`INKEY(0)` で押されているキーを読む | A で減らす、D で増やす、SPACE で終わる |
| `FMANDEL.SL` | FLOAT の計算（マンデルブロ集合を 32 × 24 の字で描く） | 描き終わったらキーで終わる |

## 2. Next の画面

| ファイル | 内容 | 操作 |
|---|---|---|
| `PICTURE.SL` | `//#PAGE` で絵（`ZXNEXT.NXI`）とパレット（`ZXNEXT.NXP`）をページに入れ、Layer 2 に出す。パレットを入れ替える。EXTEND W で絵の入った NEX になる | O で元の色、N で反転、SPACE で終わる |
| `SPRITES.SL` | スプライト（`SPR_LOAD`、`SPR_SET`、`SPR_MOVE`、`SPR_SCALE`）、`GETKEY` でいくつものキー、`STICK`、`ZXN_VSYNC`。`//#PAGE` で `SPR.SPR` | Q A O P かジョイスティックで大きなポッサムを動かす。SPACE で終わる |
| `TILES.SL` | タイルマップ（`TILE_*`）。`//#PAGE` で `BLOCK.TIL` と `BLOCK.NXP`。マップをページ 11（6000H）に置き、横に流す | SPACE で終わる |

## 3. 音とファイル

| ファイル | 内容 | 操作 |
|---|---|---|
| `SOUND.SL` | AY に直接書いて鳴らす（`PORT[$FFFD]`、`PORT[$BFFD]`）。曲（A と B）と効果音（C） | 1 レーザー、2 爆発、3 コイン。SPACE で終わる |
| `MUSIC.SL` | Arkos Tracker の曲と効果音を、Arkos の再生部（`PSGAKM.BIN`）で鳴らす。`//#PAGE` で読み込んだファイルを E000H・B000H・C000H へコピーする | 1 2 3 で効果音を A B C に、P で一時停止・再開、SPACE で終わる |
| `REACT.SL` | ファイルの読み書き（`FOPEN`、`FREAD`、`FWRITE`、`FCLOSE`、`GETREG()` の後の `^CARRY`）。いちばん良い記録を `REACT.DAT` に残す | `*` が出たら SPACE。キーで終わる |

## 4. まとめと、その先

| ファイル | 内容 | 操作 |
|---|---|---|
| `CATCH.SL` | 小さなゲーム。ポッサム（スプライト）で、落ちてくる玉（プログラムが描いたパターン）を受ける。レンガの床（タイルマップ）、AY の効果音、ハイスコアを `CATCH.DAT` に残す。玉は少しずつ速くなる | O P かジョイスティックで動く。3 つ落とすと終わり。SPACE でもう一度、Q で終わる |
| `BANKS.SL` | 8K のページを窓（MMU2）で付け替えて、ページ 31〜55 に書いて読み戻す。ページ 30 に走らせた回数を残す（IDE の中では、走らせるたびに続いて数える） | キーで終わる |
| `RAINBOW.SL` | `#ASM` の機械語を `MACHINE` で呼ぶ。Z80N の命令 `MUL D,E` | SPACE で終わる |
| `MODULE.SL` | `#MODULE`: 関数を 8K のページに置き、`ZXN_MODULE(n)` で窓（C000H〜DFFFH）に出してから呼ぶ。モジュールの変数は、ほかのモジュールに替えても残る。0000H〜3FFFH を RAM にする（`CONST __LOWRAM`）使い方も見せる | キーで終わる |
| `FURUI.SL` | 1 万バイトの配列、`WORK` で変数の場所を決める、スクロールしない画面への出し方 | キーで終わる |
| `TONE.SL` | AY に一定の音（ラ、周期 249）を出し続ける。チューナーで測ると、AY の周波数（1.75MHz なら 439Hz）が分かる | キーで止まる |

## 見本ごとの補足

- `STARS.SL`、`FMANDEL.SL`、`FURUI.SL` は、PC の SLANG コンパイラの見本を、Next の 32 × 24 の画面に合わせて直したものです。
- `FURUI.SL` の配列（10,001 バイト）は、変数の既定の場所（D000H から。E000H の手前の 1K はスタック）に入らないので、`WORK $A000;` で場所を変えています。
- `PICTURE.SL` は、`ZXNEXT.NXI` と `ZXNEXT.NXP` を同じフォルダに置いてから走らせます。この 2 つは、PC の SLANG コンパイラの見本（`examples/zxn/zxnext.nxi`、`zxnext.nxp`）の絵をコピーしたものです。ほかの絵にするときは、同じ形（256 × 192、1 ドット 1 バイトの `.NXI` と、512 バイトの `.NXP`）のファイルを、同じ名前で置き替えてください。
- `REACT.SL` の値は、`*` が出てから SPACE を押すまでに、キーを見た回数です（小さいほど速い）。秒ではありません。CPU の速さで変わります。`REACT.DAT` を消すと、記録も消えます。
- `SPR.SPR`、`BLOCK.TIL`、`BLOCK.NXP` は、PC の SLANG コンパイラの見本（`examples/zxn/spr.spr`、`block.til`、`block.nxp`）をコピーしたものです（`SPR.SPR` で絵があるのは、パターン 0 のポッサムだけです）。差し替えるときは、同じ形（`.SPR` は 1 パターン 256 バイト、`.TIL` は 1 タイル 32 バイト、`.NXP` は 512 バイト）のファイルを、同じ名前で置き替えてください。
- `SPRITES.SL` と `CATCH.SL` のスプライトの絵は、Positive Possum（ポッサム）です。絵の周りは透明の色（E3H）なので、四角くならずに形のとおりに重なります。
- `SOUND.SL` の曲は、この見本のために作った短いものです。
- `CATCH.SL` は `SPR.SPR`、`BLOCK.TIL`、`BLOCK.NXP` を使います（`SPRITES.SL`、`TILES.SL` と同じファイル）。
- `MUSIC.SL` の `PSGAKM.BIN` は、Arkos Tracker 3.7 の AKM の再生部を Next 用にビルドしたものです（SLANG の PC 版のプロジェクトが作りました。MIT ライセンスで、文は `ARKOS.TXT` にあります）。`BGM.AKM`・`SE.AKX` は、SLANG の PC 版の X1 の見本の曲と効果音です（X1 用に作られたものなので、Next では少しゆっくり鳴り、効果音の高さがずれることがあります）。
- `MODULE.SL` は、モジュールのページと窓の様子（`MMU6=40` など）を画面に出します。書き方は [language.md](language.md) の「モジュール」にあります。
