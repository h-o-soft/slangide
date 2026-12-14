# MSX のテスト環境（openMSX＋C-BIOS＋Nextor）

MSX 向けのコマンドラインコンパイラ（予定）の土台として、slangc で作った COM を openMSX の上の Nextor で実行し、結果を自動で確かめる仕組みです。
**実機の BIOS の ROM は使いません。** 使う物はすべて自由に入手でき、リポジトリには 1 バイトも入れません（準備のスクリプトがリポジトリの外に取ってきます）。

## 使う物

| 物 | 入手元 | 中身・ライセンス | 置き場 |
|---|---|---|---|
| openMSX 19.1 | Ubuntu の `apt`（`sudo apt install openmsx`） | エミュレータ本体（GPL） | システム（`PATH` の `openmsx`）。環境変数 `OPENMSX` で別の物を指定できる |
| C-BIOS＋Nextor の機械 | [Hesoten/cbios-nextor_FDD-and-turboR](https://github.com/Hesoten/cbios-nextor_FDD-and-turboR) の v1.0.1 リリースの `cbios-nextor-fdd-openMSX.zip` | 機械の設定 18 個、ディスク起動とターボ R に対応した C-BIOS（BSD）、C-BIOS で動くように手を入れた Nextor 2.1.4 に TC8566AF の FDC ドライバを足した ROM、A to C 氏の自由に配布できる漢字 ROM イメージ。ライセンスの文書が同梱されている | `~/.cache/slangide/msx` を基点とした `home/share/` |
| `NEXTOR.SYS` 2.13 | [Konamiman/Nextor](https://github.com/Konamiman/Nextor) の v2.1.3 リリース | Nextor の DOS 本体（Nextor のライセンス） | `~/.cache/slangide/msx/dos/` |
| `COMMAND2.COM` 2.44 | Konamiman/Nextor の v2.1.0 リリースの `tools.zip` の中 | コマンドインタプリタ（同上） | 同上 |

- 置き場は環境変数 `SLANGIDE_MSX_HOME` で変えられます。
- 準備のスクリプト `tools/msx/setup.py` は、取ってきたファイルの SHA-256 をスクリプトに書いた値と照合してから展開します。ZIP からは決まった名前のファイルだけを取り出します。
- **配布しない・コミットしない:** Nextor のライセンスは、無料での使用と配布を認めていますが、販売と、作者の許しの無い改変物の作成は認めていません。cbios-nextor の Nextor は C-BIOS で動くように手を入れた物で、作者の許しを得ているかは分かりません。そのため、このリポジトリでは使うだけにして、配る物にもリポジトリにも入れません。
- Nextor 3 の `COMMAND3.COM` は、この ROM（カーネル 2.1.4）では `Wrong version of Nextor` で止まります。Nextor 2 の `COMMAND2.COM` を使います。

## 準備

```sh
sudo apt install openmsx          # 一度だけ（管理者の操作）
python3 tools/msx/setup.py        # ~/.cache/slangide/msx に取ってくる
```

- openMSX を入れずに試す場合は、`OPENMSX` に実行ファイル（またはそれを起動するスクリプト）を指定します。
- openMSX または準備のファイルが無い場合、MSX のテストはスキップされます。ほかのテストには影響しません。

## テストの実行

```sh
AILZ80ASM=/path/to/AILZ80ASM SLANG_HOME=/path/to/SLANG-compiler python3 -B -m unittest tests.msx.test_msx_emu -v
AILZ80ASM=/path/to/AILZ80ASM SLANG_HOME=/path/to/SLANG-compiler python3 -B -m unittest tests.msx.test_msx_parts -v
```

`python3 -B -m unittest discover -s tests` にも含まれます。テストの COM は `$SLANG_HOME` の `slangc`（`SLANGC` で変更可能）と AILZ80ASM で作ります。5 件で 10 秒ほどです。

## 仕組み（`tests/msx/harness_msx.py`）

- `Session` に手順を並べ、`run()` で openMSX を 1 回起動して実行します。
  - 実行のたびに 720KB のフロッピーイメージを作り（openMSX の `diskmanipulator`）、`NEXTOR.SYS`・`COMMAND2.COM` と渡されたファイルを入れて、ドライブ A から起動します。
  - 手順: `command`（打って、プロンプトに戻るまで待つ）、`start`／`finish`（打ってすぐ次へ進み、後でプロンプトを待つ。実行中のプログラムを調べるとき）、`wait`、`wait_until`（Tcl の式が真になるまで待つ）、`screen`（テキスト画面の文字）、`read_bytes`（openMSX のデバッグ対象 `memory`・`VRAM`・`PSG regs`・`VDP regs` など）、`peek16`、`shot`（PNG）。
  - 終わった後のディスクの中身（フォルダの下も）を `Result.files` で返します。
- 画面は出しません（`SDL_VIDEODRIVER=dummy`）。速度制限を外して実行するので、MSX の 30 秒が実時間 1 秒ほどです。待ち時間はすべて MSX の秒で数えます。
- openMSX の Tcl スクリプトをコルーチンとして書き、`after time` で MSX の時間を待ちます。結果は 1 行ずつファイルに書き、Python が読みます。
- 細かい点（いずれも実際につまずいた所）:
  - プロンプトの判定: 最後の空でない行が `A:¥>` の形（画面の左に 1 桁の余白があるので、前後の空白を除いて見る）で、かつ打つ前と画面が変わっていること。
  - 最初のプロンプトの後、1 秒待ってから打ちます。ターボ R では、プロンプトが出た直後に打ったキーが失われます。
  - コマンドは、キーマトリクスを押す `type` ではなく、BIOS のキーバッファに入れる `type_via_keybuf` で打ちます。`type` では、プログラムが終わってプロンプトに戻った直後に打つと、最初のキーが 2 回入ることがありました（TPA を全部使う `SLANG` の後に多い）。
  - openMSX の設定は Tcl のグローバル変数です。手続きの中では `set ::throttle off` と書きます（`set throttle off` は局所変数になり、効きません）。
  - 速度制限を外したままでは画面が描かれず、スクリーンショットが真っ黒になります。`shot` は撮る間だけ制限を戻します。
  - DOS のプロンプトで待っている間、CPU はたいてい BIOS の中にいて、ページ 0 は ROM です。ページ 0 の値（`0006H` など）は COM から読みます。
  - Tcl に渡す文字列は、すべて base64 にして渡します（中括弧などで壊れないように）。

## 機械

| 名前（`-machine`） | 中身 |
|---|---|
| `C-BIOS_MSX2+_FDD_JP`（既定） | MSX2+（V9958）、MSX-MUSIC、漢字 ROM、マッパー 512KB、Nextor＋FDD |
| `C-BIOS_MSXturboR_FDD` | ターボ R（R800）、MSX-MUSIC、漢字 ROM、Nextor＋FDD |

## 確認結果（2026-12-10、openMSX 19.1、cbios-nextor v1.0.1、Nextor カーネル 2.1.4・`NEXTOR.SYS` 2.13・`COMMAND2.COM` 2.44、SLANG `70cc1b3`）

| テスト | 内容 | 結果 |
|---|---|---|
| M1 | C-BIOS が Nextor を起動し、プロンプトが出る（MSX2+・ターボ R） | 通る |
| M2 | slang の `msx2` 環境の COM が実行でき、プロンプトに戻る。TPA の上端 | 通る。BDOS の入口（`(0006H)`）は両機とも `D906H`（TPA は `D905H` まで、約 54KB） |
| M3 | `msx2` 環境のファイル関数（MSX-DOS 2 のハンドル）で、フォルダの中のファイルを書いて読み戻す | 通る |
| M4 | `libmsx_psg`（`msxlsx` 環境）の PSG ドライバが Nextor の上で鳴り、止まり、H.TIMI を戻す | 通る。鳴っている間はミキサー（レジスタ 7）でトーン A がオン、音量 15。止めると音量 0、H.TIMI は元に戻る |
| M5 | slang のサンプル `MSXSPDRV.SL`（`msxlsx` 環境、スプライトドライバ） | 通る。SCREEN 2 で表示がオン、スプライトの属性テーブルが 1 フレームごとに並べ替わる |
| M6 | コマンドラインコンパイラが使う DOS 2 の呼び出し（`tests/msx/dos2probe.asm`）: `EXTBIO` によるマッパーサポート、ユーザーセグメントをページ 2 に割り当てての `_READ`・`_WRITE`（16KB）、ページ 2 の復帰、`PROGRAM`、`_TERM` のエラーコードと COMMAND2 の表示 | 通る（MSX2+・ターボ R）。セグメントは全 20H、空き 15H。割り当てたセグメントへの読み書きは正しい。`PROGRAM` は `A:\PROBE.COM`。`_TERM` 1〜31 は表示なし、32〜63 は `*** User error n`、64 以上は DOS のエラーメッセージ |
| M7 | コマンドラインコンパイラ（`docs/msx.md`）: `SLANG.COM`・`SLANG.DAT` を置いて `SLANG` を実行する | 通る（MSX2+・ターボ R）。生成した COM は MSX-DOS 2 のテスト用エミュレータで生成したものとバイト単位で同一で、動作する。エラー行の表示、フォルダ内のソースと `#INCLUDE`、`PATH` 経由で実行しても `SLANG.DAT` が見つかること |
| M8 | コマンドラインコンパイラのコンパイルを、途中で CTRL+C・CTRL+STOP（キーボードのマトリクスで押し続ける）で止める（35KB のソースの前処理・コード生成の途中、出力のある HELLO の途中） | 通る（MSX2+）。コンパイラは DOS の中断と同じエラーコード（CTRL+C は 9EH、CTRL+STOP は 9FH）で終わり、COMMAND2 が `*** Ctrl-C pressed`・`*** Ctrl-STOP pressed` と表示する。表示は COMMAND2 がフロッピーから自身を読み直した後で、押してから 138〜143 フレーム（上限 240。止まるまでの時間はテスト用エミュレータで 0.35 秒以内を確認）。C-BIOS は CTRL+C を ^C にしないので、ここで止めるのは常にコンパイラ自身の判定。`NAME.COM`・`NAME.MAP` は作られず、前回のものは変わらない。その後 HELLO を 3 回続けてコンパイルできる（セグメントが返っている）。キーを離す前に DOS へ戻るため、押していた C がプロンプトに入力される |
| M9 | 8.3 に収まらない名前（`SLANG MSXSPDRV2`。そこには `MSXSPDRV.SL` だけがある） | 通る（MSX2+）。`SLANG: not an MSX-DOS name (8.3): MSXSPDRV2.SL` と表示し、`MSXSPDRV.COM` を作らない。続く `SLANG MSXSPDRV` は通る。直す前の版では、DOS が名前を切り捨てて `MSXSPDRV.SL` をコンパイルし、`MSXSPDRV.COM` を書いた（表示は `MSXSPDRV2.COM`） |

## MSX の部品をコマンドラインコンパイラの COM で（`tests/msx/test_msx_parts.py`）

同じソースを slangc（`-E msx2`）とコマンドラインコンパイラ（`SLANG.COM`。MSX-DOS 2 のテスト用エミュレータの上でコンパイル）でそれぞれ COM にし、openMSX でそれぞれ実行して、同じ時点の機械の状態を比べます。ランタイムの断片は両方とも同じソースから作られ、違うのはリンク（どの断片を選び、どこに置き、どうつなぐか: `msx2` の H.TIMI の入口をページ 3 に置く仕組み、`@init_code`、終了時の復帰）なので、リンクの形ごとに 1 回以上通します。計算・表示・ファイルなど機械に触らない部分は、テスト用エミュレータの上で Next の言語テストのソースを slangc と比べるテスト（`test_msx_cli.py`）で確かめています。

| テスト | 内容 | 比べる物 |
|---|---|---|
| 部品 1 | slang の例 `MSX2VDP.SL`（枠・線・透明つきの複写・縦スクロール） | VRAM 128KB・VDP のレジスタ・パレット、キーで終わった後のレジスタ（画面の復帰） |
| 部品 2 | `VDP_PSET`（XOR も）・`VDP_CIRCLE`・`VDP_PUT`・`VDP_BFILL`（OR・AND・NOT）・`VDP_DISPPAGE`・`VDP_HSCROLL`・`VDP_VSCROLL`・`VDP_PALETTE`（SCREEN 5）、`VDP_LINE`・`VDP_BOX`・`VDP_COPY`・`VDP_PALINIT`（SCREEN 8）、`VDP_POINT` の値 | 各段の VRAM・レジスタ・パレット、表示された値（描いた色であること） |
| 部品 3 | slang の例 `MSX2PIC.SL` と `VDP_BLOAD`（`PIC.SC5` は `tools/msx/make_pic.py`）。ファイルが無い・BSAVE の形でない・途中で切れている | ページ 0 がファイルの中身と同じこと、エラーの番号 1・2・3 |
| 部品 4 | PSG ドライバ（H.TIMI）: 鳴らす・`PSG_PAUSE`・`PSG_RESUME`・`PSG_SFX`・`PSG_END` | 同じ割り込みの回数での PSG のレジスタ、H.TIMI（`FD9FH`）が元に戻ること |
| 部品 5 | slang の例 `MSXSPDRV.SL`（`MSXGRP.LIB`、`SPDRV_`。終わらないプログラム） | スプライトの属性テーブルの並び、RIGHT で自機が動くこと |
| 部品 5（2） | slang の例 `MSXSPDRV2.SL`（`SPDRV2_`、`#ASM` の `0b` の 2 進数、ランタイムが読むプログラムの表 `sprite_color_table`） | 両方の COM で、表示中のスプライトの色がどれも `sprite_color_table` の 16 バイトの行であること。2 つの属性テーブルのスプライトの位置とパターンが同じこと。色は `RND` で決まり、`RND` のシードは R レジスタから取得するので、実行ごとに違うことがある。そのため、どの色を選んだかは比べない |
| 部品 6 | `STRIG(0〜4)`・`STICK2(0)`・`INKEY(0)` | 画面に出た値（SPACE で `STRIG(0)`、RIGHT で `STICK2` の 2） |

- **時刻のそろえ方:** 2 つの COM は大きさも初めの処理の時間も違うので、「起動から何秒」ではそろいません。テストは、両方に見える出来事（スクロールが始まる、PSG の音量が 15 になる、など）を 1 フレームごとに待ち（`Session.mark`）、そこから何フレーム後（`wait_ticks`。1 フレームに割り込み 1 回）に読みます。JIFFY（`FC9EH`）は使いません（`MSXGRP.LIB` の `WAIT_VSYNC` が 0 に書き戻すため）。
- **プログラムのループで変わる物:** 割り込みでなくプログラムのループが変える物（部品 5 のスプライトの表の切り替え）は、2 つのコンパイラのコードの速さの違いで、見えるフレームが 1 つずれることがあります。部品 5 はフレームごとの値ではなく、表の中身の並び（続けて同じ物を除く）を比べます。
- **網羅:** `libmsx_vdp` の関数（`@param_count` のある物）、PSG ドライバの関数、`SPDRV_` の関数、`STRIG`・`STICK2`・`VDP_BLOAD` が、部品 1〜6 のどれかのソースで呼ばれていることも確かめます（slang が関数を足すと、このテストが落ちて分かります）。
- **確かめていない物:** `libmsx_iot`（MSX0 の IoT の口。openMSX に無い）、プリンター。
- 8 件で 20 秒ほどです。

**PSG ドライバ（M4）:** SLANG `6505f0f` までは Nextor の上で動きませんでした。`PSG_INIT` などの `@calls` に、ドライバ本体のある `PSG_PROC` の断片が含まれていなかったこと（プログラムが `PSG_PROC` を呼ばないとアセンブルできない）と、ドライバが BIOS（`GICINI`・`WRTPSG`）を直接 `CALL` していたこと（MSX-DOS の上ではページ 0 は RAM なので戻ってこない）の 2 つです。slang 側の `fba9d20`（PR #321）で、`@calls` が直り、PSG にはポートへ直に書くようになったので、M4 はそのまま通ります。`SLANG_HOME` のランタイムがそれより古いとき（`libmsx_psg.asm` の `WRTPSG` が BIOS の `0093H` を指す `EQU` のとき）は、M4 はスキップします。

**`msxlsx` 環境で気を付けること（テストを書いて分かったこと）:**
- プログラムは `CONST ASM MSXROMADR = …;` を定義する必要があります（ランタイムが参照する）。`$4000` にすると、コードを `4000H` からに置きます。
- H.TIMI から呼ばれるコード（PSG ドライバなど）は、`4000H` 以上に置く必要があります。MSX-DOS の上では、H.TIMI が呼ばれるときページ 0 は BIOS なので、`4000H` 未満にあるドライバには飛べません。slang のサンプルが `MSXROMADR = $4000` にしているのはこのためと思われます。
- `VSYNC()` は MSX のランタイムでは空の関数です（何もせず戻る）。時間待ちは JIFFY（`FC9EH`。割り込みごとに 1 増える）で数えます。
- PSG ドライバは、トラックを始めるときにトーンとノイズを両方オフにします。音を出すには、トラックのデータにミキシングのコマンド（`217` と値）を入れます。M4 はトラックの頭に `217, 2` を置き、ミキサー（レジスタ 7）が `BEH`（トーン A がオン）になることを確かめています。

## 実機との違い

- **C-BIOS は BASIC を持たず、BIOS の呼び出しの一部しか実装していません。** BASIC の ROM を呼ぶプログラムは動きません。実装の無い BIOS の呼び出しを使う部品は、実機と違う動きをします。実機（OneChipBook など）での確認は別に必要です。
- **Nextor のカーネルの版が違います。** ここでは 2.1.4、手元で確かめる予定の実機（OneChipBook、OCM-PLD 3.9.2）は 3.0.1 です（`NEXTOR.SYS` 2.13 と `COMMAND2.COM` 2.44 は同じ）。
- **記憶装置とマッパーが違います。** ここでは 720KB のフロッピーとマッパー 512KB、OneChipBook は SD カードとマッパー 2MB です。
- 速さ: ここでは MSX の時間で数えるので、ディスクの速さは確かめられません。
