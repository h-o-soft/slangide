# サンプルプログラム

配布ファイル（ZIP）の `SLANGIDE` フォルダに収録されているサンプルプログラムの一覧です（ソースリポジトリでは `samples/` にあります）。SD カードの任意のフォルダ（最初は `C:/SLANGIDE/` が便利です）に配置し、EXTEND L で開いて EXTEND R で実行します。EXTEND W で NEX ファイルに書き出せば、NextZXOS のブラウザから単独起動できます。

サンプルソース内のコメントは英語で記述しています（IDE エディタの画面表示が ASCII 文字専用のため）。

並び順は [README.md](README.md) の「次にやること」と揃えています。

## 1. 基本

| ファイル | 内容 | 操作 |
|---|---|---|
| `HELLO.SL` | `PRINT`、`FOR`、`LOCATE`、キー入力待ち。IDE での実行から NEX 書き出しまでの基本の流れ | キーで終わる |
| `STARS.SL` | 配列、固定小数点（8.8）による移動処理、`RND`、`INKEY(0)` で押下中のキーを取得 | A で減らす、D で増やす、SPACE で終わる |
| `FMANDEL.SL` | FLOAT による浮動小数点計算（マンデルブロ集合を 32 × 24 のテキスト画面に描画） | 描き終わったらキーで終わる |
| `INPUT.SL` | 数当てゲーム。行入力（`INPUT`）、`COLOR` による文字色設定、`CLS`、最下行での自動スクロール | 1〜100 の数を入力して ENTER（大小のヒントを表示）。0 で終わる |

## 2. Next の画面機能

| ファイル | 内容 | 操作 |
|---|---|---|
| `PICTURE.SL` | `//#PAGE` で画像（`ZXNEXT.NXI`）とパレット（`ZXNEXT.NXP`）をページに読み込み、Layer 2 に表示。パレットの切り替えも行う。EXTEND W で画像データ込みの NEX になる | O で元の色、N で反転、SPACE で終わる |
| `L2DRAW.SL` | Layer 2（256 × 192）に描く関数。`L2_LINE` の線、`L2_BOX` の枠、`L2_BFILL` の塗った四角、`L2_PSET` の点で絵を描き、`L2_POINT` で色を読み戻して `POINT CHECK: OK` を表示。続いて、表示していない画面に `L2_DRAWBANK` で四角を描き、フレームごとに `L2_SETRAM` で 2 つの画面を入れ替えて動かす（ちらつかない）。パレットは色番号 = `RRRGGGBB`、E3H は透明でテキスト画面が見える | キーで四角の動きへ、SPACE で終わる |
| `SPRITES.SL` | スプライト（`SPR_LOAD`、`SPR_SET`、`SPR_MOVE`、`SPR_SCALE`）、`GETKEY` による複数キー同時読み取り、`STICK`、`ZXN_VSYNC`。`//#PAGE` で `SPR.SPR` を読み込み | Q A O P またはジョイスティックで大きなポッサムを動かす。SPACE で終わる |
| `SPR16.SL` | 16 色スプライト（`SPR_SET` に `SPR_ATTR4`、`SPR_SCALE` に `SPR_4BIT`）。パターンをプログラム内で生成し、パレットオフセットで色を変更。下段のスプライトは属性テーブルを `SPR_UPDATE` で一括更新 | Q A O P またはジョイスティックで玉を動かす（玉と縞模様の 16 × 16 の四角が重なると緑）。SPACE で終わる |
| `TILES.SL` | タイルマップ（`TILE_*`）。`//#PAGE` で `BLOCK.TIL` と `BLOCK.NXP` を読み込み。マップをページ 11（6000H）に配置し、横スクロールする | SPACE で終わる |

## 3. サウンドとファイル

| ファイル | 内容 | 操作 |
|---|---|---|
| `SOUND.SL` | AY 音源レジスタへ直接書き込んで発音（`PORT[$FFFD]`、`PORT[$BFFD]`）。BGM（チャンネル A・B）と効果音（チャンネル C） | 1 レーザー、2 爆発、3 コイン。SPACE で終わる |
| `MUSIC.SL` | Arkos Tracker の BGM と効果音を、Arkos プレイヤー（`PSGAKM.BIN`）で再生。`//#PAGE` で読み込んだファイルを E000H・B000H・C000H へコピーして使用 | 1 2 3 で効果音を A B C に再生、P で一時停止・再開、SPACE で終わる |
| `PCM.SL` | PCM（波形の音）。`//#PAGE` でページに読み込んだ効果音を `PCM_PLAY` で 1 回、エンジン音を `PCM_LOOP` で繰り返し鳴らす。`PCM_UPDATE()` を 1 フレームに 1 回呼び、鳴っている間は `PLAYING` を表示。AY のチャンネル A の音（440Hz）も同時に鳴らせる | 1 爆発、2 レーザー、3 コイン、4 エンジン音（繰り返し）の開始・停止、5 AY の音の開始・停止。SPACE で終わる |
| `REACT.SL` | ファイルの読み書き（`FOPEN`、`FREAD`、`FWRITE`、`FCLOSE`、`GETREG()` の後の `^CARRY` 判定）。ベスト記録を `REACT.DAT` に保存 | `*` が出たら SPACE。キーで終わる |
| `PAGELOAD.SL` | 実行中に画像（`ZXNEXT.NXI`、48K）を `FREADPAGE` でページ 32〜37 へ 8K ずつ読み込み（1 ページごとに `*` を表示）、パレット（`ZXNEXT.NXP`）を `FREAD` で読んで Layer 2 に表示。`GETREG()` の後の `^CARRY`・`^A` で読み込みの失敗を判定 | SPACE で終わる |

## 4. まとめと応用

| ファイル | 内容 | 操作 |
|---|---|---|
| `CATCH.SL` | ミニゲーム。ポッサム（スプライト）を操作して、落ちてくる玉（プログラム内で生成したパターン）をキャッチする。レンガの床（タイルマップ）、AY 効果音、ハイスコアを `CATCH.DAT` に保存。玉は徐々に速くなる | O P またはジョイスティックで移動。3 つ落とすと終了。SPACE でもう一度、Q で終わる |
| `BANKS.SL` | 8KB ページを MMU スロット 2（MMU2）でマッピングを切り替えながら、ページ 31〜55 に書き込んで読み戻すテスト。ページ 30 に実行回数を保存（IDE 内では実行のたびにカウントを継続） | キーで終わる |
| `DMA.SL` | `DMA_FILL`・`DMA_COPY`（Next の DMA）と `MEMSET`・`MEMCPY` で同じ処理をして、かかった時間をラスターライン（1 ライン 64 マイクロ秒）で比べる。28MHz では画面のドット 6,144 バイト、3.5MHz では色 768 バイト。DMA が何倍速いかも表示。最後に、範囲が重なった `DMA_COPY` の結果を確かめて `COPY CHECK: OK` を表示 | キーで終わる |
| `RAINBOW.SL` | `#ASM` で記述した機械語ルーチンを `MACHINE` で呼び出す例。Z80N 追加命令 `MUL D,E` を使用 | SPACE で終わる |
| `MODULE.SL` | `#MODULE` の使用例。関数を 8KB ページに配置し、`ZXN_MODULE(n)` で MMU スロット（C000H〜DFFFH）へマッピングを切り替えて呼び出す。モジュールの変数は別モジュールへ切り替えても保持される。0000H〜3FFFH を RAM 化する（`CONST __LOWRAM`）例も収録 | キーで終わる |
| `FURUI.SL` | エラトステネスの篩（10,000 までの素数を求めるプログラム）。1 万バイトの配列、`WORK` による変数配置領域の変更、`LOCATE` で 1 画面に並べて表示する方法 | キーで終わる |
| `TONE.SL` | AY 音源で一定の音（ラ、周期 249）を出し続けるプログラム。チューナーで測定すると AY クロック（1.75MHz なら 439Hz）を確認できる | キーで終わる |

## サンプルごとの補足

- `STARS.SL`、`FMANDEL.SL`、`FURUI.SL` は、PC 版 SLANG コンパイラのサンプルを Next の 32 × 24 画面に合わせて調整したものです。
- `FURUI.SL` の配列（10,001 バイト）は、既定の変数配置領域（D000H 開始、E000H 手前の 1KB はスタック）に収まらないため、`WORK $A000;` で配置先を変更しています。
- `PICTURE.SL` は、`ZXNEXT.NXI` と `ZXNEXT.NXP` を同じフォルダに配置してから実行します。この 2 ファイルは PC 版 SLANG コンパイラのサンプル（`examples/zxn/zxnext.nxi`、`zxnext.nxp`）からコピーしたものです。別の画像を表示したい場合は、同じ形式（256 × 192・1 ピクセル 1 バイトの `.NXI` と、512 バイトの `.NXP`）のファイルで同名置き換えしてください。
- `PAGELOAD.SL` は、実行中に `ZXNEXT.NXI` と `ZXNEXT.NXP` をファイルから読み込みます（`//#PAGE` を使わないため、EXTEND W の NEX には含まれません）。NEX で実行する場合も、NEX ファイルと同じフォルダにこの 2 ファイルを配置してください。
- `REACT.SL` のスコアは、`*` が表示されてから SPACE が押されるまでにキーをポーリングした回数です（小さいほど高速）。秒単位ではなく、CPU クロックによって値が変わります。`REACT.DAT` を削除すると記録がリセットされます。
- `SPR.SPR`、`BLOCK.TIL`、`BLOCK.NXP` は、PC 版 SLANG コンパイラのサンプル（`examples/zxn/spr.spr`、`block.til`、`block.nxp`）からコピーしたものです（`SPR.SPR` に絵柄が入っているのはパターン 0 のポッサムのみです）。差し替える場合は、同じ形式（`.SPR` は 1 パターン 256 バイト、`.TIL` は 1 タイル 32 バイト、`.NXP` は 512 バイト）のファイルで同名置き換えしてください。
- `SPRITES.SL` と `CATCH.SL` のスプライト画像は Positive Possum（ポッサム）です。周囲は透明色（E3H）になっているため、矩形にならず輪郭どおりに背景と合成されます。
- `SOUND.SL` の曲は、本サンプル用に作成したオリジナルの小曲です。
- `PCM.SL` の音（`BOOM.PCM`・`LASER.PCM`・`COIN.PCM`・`ENGINE.PCM`。符号なし 8 ビット・モノラル）は、本サンプル用に Python のスクリプト（リポジトリの `tools/pcmsynth.py`）で合成したものです。爆発の音（11,025 バイト）はページ 30 と 31 にまたがります。自分で用意した音を鳴らす場合は、[library.md](library.md) の「PCM（波形の音）」のデータの形にしてください。
- `CATCH.SL` は `SPR.SPR`、`BLOCK.TIL`、`BLOCK.NXP` を使用します（`SPRITES.SL`・`TILES.SL` と共通のデータファイルです）。
- `MUSIC.SL` の `PSGAKM.BIN` は、Arkos Tracker 3.7 の AKM プレイヤーを Next 用にビルドしたものです（PC 版 SLANG コンパイラのプロジェクトによるビルド。MIT ライセンスで、ライセンス本文は `ARKOS.TXT` に収録しています）。`BGM.AKM`・`SE.AKX` は、PC 版 SLANG コンパイラの X1 用サンプルに収録されている曲と効果音です（X1 向けに作られたデータのため、Next ではややゆっくり再生され、効果音の音程がわずかに異なる場合があります）。
- `MODULE.SL` は、モジュールの配置ページと MMU スロットの状態（`MMU6=40` など）を画面に表示します。`#MODULE` の詳しい記述方法は [language.md](language.md) の「モジュール」を参照してください。
