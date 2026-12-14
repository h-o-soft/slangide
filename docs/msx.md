# MSX-DOS 2／Nextor 版コマンドラインコンパイラ（ホスト `msx`）

MSX-DOS 2 または Nextor 上で `SLANG HOGE.SL` を実行すると、同じフォルダに `HOGE.COM`（slang の `msx2` 環境の COM）を生成する。SLANG IDE の 3 つ目のホストであり、エディタや画面 UI を持たないコマンドライン形式である。共通コンパイラ（`src/common/compiler`）は Next 版・X1 版と同一のものを使用する。

対象: MSX2 以降、MSX-DOS 2 または Nextor、メモリマッパー（DOS 2 のマッパーサポートルーチン）。MSX-DOS 1 では起動を中止する。

## 使い方

```
SLANG [/M] NAME[.EXT]
```

- 拡張子を省略すると `.SL` を補う。出力は同じフォルダの `NAME.COM`。`/M` を付けるとマップファイル `NAME.MAP` も出力する（形式は X1 版の `SOURCE.MAP` と同じ）。コンパイル中に読み込んだファイル（`#INCLUDE` 等）の最後の名前が `NAME.MAP` と同じ（大文字小文字を区別しない）場合は、そのファイルを上書きしないよう `NAME.MAP` を書かず、`Warning: NAME.MAP was not written.` を表示する（X1 版・Next 版のマップ名 `SOURCE.MAP` という名前のファイルを読んでも、ここでは特別に扱わない）。
- コンパイル中に読み込んだファイル（`#INCLUDE`、`#ASM` の `INCLUDE "f",B`）の名前（フォルダを除く。大文字小文字を区別しない）が `NAME.COM` と同じ場合は、そのファイルを上書きしないよう `NAME.COM` を書かず、`NAME.COM was not written: the compile read a file of that name.` を表示して `_TERM 1` で終了する（別のフォルダの同じ名前のファイルでも同様）。
- 拡張子が `COM`・`MAP` のソースは、ファイルを開く前にエラーとする（出力ファイル名はソース名の拡張子を置き換えて作るため、出力がソースを上書きしないようにする）。
- 名前は 8.3 に収める。コマンドラインの名前とその途中のフォルダの名前は、どれも本体 1〜8 文字・`.` は 1 つまで・拡張子 3 文字までとする（`.`・`..`、ドライブ 1 文字、ルートは使える）。収まらない名前は、ファイルを開く前に `SLANG: not an MSX-DOS name (8.3): NAME` と表示して `_TERM 1` で終了する。MSX-DOS は 9 文字目以降を黙って切り捨てるので、検査しないと別のファイルを読み書きしてしまう（`SLANG MSXSPDRV2` が `MSXSPDRV.SL` をコンパイルして `MSXSPDRV.COM` を書き、表示は `MSXSPDRV2.COM` になっていた）。63 文字を超える名前は、これまでどおり使い方の表示で終了する（切り詰めては使わない）。
  - `#INCLUDE` と `#ASM` の `INCLUDE "f",B` の名前も同じように検査し、収まらない名前は DOS に渡さない（`K_FOPEN` が `.IFNM` を返す）。表示は開けなかった場合と同じで、`#INCLUDE file not found, too big or nested too deeply` か `#ASM: the file cannot be included` である。
- `#INCLUDE` のファイル名は、ドライブ指定もルートからのパスも無い場合、ソースのあるフォルダを起点とする（slangc と同じ。ただし slangc は入れ子の `#INCLUDE` を取り込む側のファイルのフォルダから探すが、本ホストは常にソースのフォルダを起点とする）。`/` は `\` として扱う。
- `SLANG.DAT` は `SLANG.COM` のあるフォルダ（COMMAND2 が環境変数 `PROGRAM` に設定するパス）から読み込む。`PROGRAM` が無い場合はカレントフォルダ。`PATH` の通ったフォルダに 2 ファイルを置けば、任意のフォルダから実行できる。
- 終了: 成功時は `NAME.COM: n bytes (0100H-xxxxH)` を出力して `_TERM 0`。失敗時（コンパイルエラー、引数・ソースの拒否、書き込み失敗）は理由を出力して `_TERM 1`（COMMAND2 はエラーコード 1〜31 では何も表示しない。テスト M6 で確認）。Ctrl+C・Ctrl+STOP で止まった場合は、コンパイラ自身の判定で見つけたときも DOS 自身が見つけて中断したときも、DOS の中断のエラーコード（Ctrl+C は `.CTRLC` = 9EH、Ctrl+STOP は `.STOP` = 9FH）で終わる。COMMAND2 は `*** Ctrl-C pressed`（または `*** Ctrl-STOP pressed`）と表示し、バッチファイルの中なら `Terminate batch file (Y/N)?` と尋ねる。どの場合も、下の `_DEFAB` の処理が後始末をする。
- コンパイルの途中で止めるには、CTRL+C（または CTRL+STOP）を `*** Ctrl-C pressed`（または `*** Ctrl-STOP pressed`）と表示されるまで押し続ける（3.58MHz で 0.35 秒以内に止まり、COMMAND2 が戻ってから表示する）。止めた場合、`NAME.COM`・`NAME.MAP` は作らず、前回のものにも触れない。
  - コンパイラ自身は文言を出さず、DOS が自ら中断するときと同じエラーコードで `_TERM` する。実機の BIOS は、DOS を呼んでいる間（割り込みが入る）に押されたままの CTRL+C を ^C としてキーバッファに入れ、DOS はそれを画面出力などの際に見つけて中断する。どちらが先に見つけても表示を同じにするためである。以前はコンパイラ自身の文言を出していたが、実機ではその出力中に DOS が中断し、文言が出なかった（2026-12-13）。
  - コンパイラは割り込みを禁止して動作するため（共通コンパイラの `C_MAIN` の `DI`）、コンパイル中は BIOS も DOS もキーを読まない。そこで、256 バイトのブロックを読み込む前（`CMX` の `X_SPIN`）と FLOAT の演算の前（`host/chost_float.inc` の `C_FLOATOP`。FLOAT 定数の厳密な変換は、ブロックを読まずに数秒かかることがある）に、キーボードのマトリクス（PPI のポート `AAH` で行を選び `A9H` を読む。行 6 ビット 1 = CTRL、行 3 ビット 0 = C、行 7 ビット 4 = STOP）を直接読む。ポート `AAH` の上位 4 ビット（CAPS ランプ・カセット・クリック）は元の値に戻す。1 回あたり約 140 クロックで、HELLO のコンパイルは約 0.3% 遅くなる。
  - 2 つの判定の間隔は、Next の言語テストのソース全部と BIG（`/M`）で最長 306 ミリ秒（2026-12-12、テスト用エミュレータ、3.58MHz）。
  - `NAME.MAP` はマップの文字ができてから一続きで書き（`XCACHE.inc` の `X_MAPWRITE` はブロックを読まない）、`NAME.COM` はコンパイラが終わってからカーネルが書くため、判定で止まるのはどちらも開く前である。
  - 押してすぐ離すと、判定の合間で止まらないことがある。止まった後、押していたキーがプロンプトに入力されることがある。起動時（`SLANG.DAT` の読み込みと検査）と `NAME.COM` の書き出しの間は、これまでどおり DOS が Ctrl+C を扱う。
- `NAME.COM` の書き込み成功とみなすのは、すべての `_WRITE` が要求バイト数を書き込み、`_ENSURE` と `_CLOSE` がエラーなく終わった場合のみ。いずれかが失敗した場合は `NAME.COM` を削除する。コンパイルエラーの場合、既存の `NAME.COM` には触れない。
- 終了の経路によらず（中断を含む）、`_DEFAB` で登録した処理が、確保したマッパーセグメントの解放、ページ 2 の元のセグメントへの復帰、書き込み途中の `NAME.COM`・`NAME.MAP` の削除を行う（どちらも、作成してから `_CLOSE` が戻るまでの間。`NAME.MAP` は `K_FOPEN` が作成モードで開いたファイル。DOS 自身が `_WRITE` や `_CLOSE` の途中で中断した場合に、書きかけを残さない）。
- 生成する COM の配置（`targets.json` の `msx2` 行。slang の `msx2.env` の `area_end`・`stack_top` と同じ `D000H`）: コードは `0100H` から、WORK の既定は `A000H`、スタックの検査範囲は `D000H` の下 1KB（`msx2.env` の `stack_size` は 512 バイト。IDE のコンパイラはどのターゲットでも 1KB を検査する）。コードと WORK は `CC00H` 未満に収める。プログラムが `WORK` を指定しておらず、WORK だけが収まらない場合は、X1 版と同じく WORK をコードの直後（slangc と同じ位置）にしてもう一度コンパイルする。実行時のスタックは `SLANGINIT` が `(0006H)` − 256 の下に置き、起動時に `__WORKEND__` + 768 が `(0006H)` を越えないかを確かめる（slang の `libmsx2_base.asm`）。

## ビルド

```sh
AILZ80ASM=... SLANG_HOME=... python3 tools/build.py --host msx
```

- 出力（`build/msx/`）: `SLANG.COM`（カーネル、0100H 起点）、`SLANG.DAT`（コンパイラ 5 ページ・補助モジュール `CMX`・ランタイムライブラリ `SLANGMSX2.SLB`。形式は X1 の `SLANGIDE.DAT` と同じ `"SLD1"`）、`SLANGMSX2.SLB`、`sizes.json`、`hashes.json`。
- SLB は libpack の env `msx2`（slang の `runtime/env/msx2.env` のライブラリ構成。`libmsx_vdp.asm` まで）に、`lib/msx_cli.asm` を加えたもの。`lib/msx_cli.asm` は `__IYCHK`（コンパイラが関数のフレーム確保後に呼び出す IY フレーム検査。コマンドライン版の COM では何もせず戻る）のみを持つ。
- slang の `msx2` は、プログラムを 0100H のまま実行する形式である必要がある（SLANG-compiler `113ceb1` 以降）。それより古いランタイム（`SLANGINIT` がプログラムを 4000H へコピーするもの。`msx2.env` に `run_org` がある）では、ビルドは `msx2 runs its image at 4000H: the runtime is older than SLANG-compiler 113ceb1` で停止する（テストはスキップする）。同じく、MSX2 の VDP の関数（`libmsx_vdp.asm`。`VDP_CIRCLE` まで）と `VDP_BLOAD` の無いランタイム（`7e19ea6` より古い）では `no VDP_CIRCLE: the runtime is older than SLANG-compiler 7e19ea6` で、終了時に VDP の R#8 を始まりの値に戻さないランタイム（`10259ca` より古い）では `no VDPR8: the runtime is older than SLANG-compiler 10259ca` で、終了時にキーバッファを空にしないランタイム（`d0a2b10` より古い）では `MSX2RESTORE leaves the key buffer: the runtime is older than SLANG-compiler d0a2b10` で停止する。
- 本ホストを追加しても Next・X1 のビルド出力は変わらない（共通のコンパイラのソースは、`XCACHE.inc` の説明の文のほかは変えていない。`targets.json` の `msx2` 行は `"elsewhere": false` により他ホストのターゲット表に含めない）。

## MSX の部品とサンプル（`samples-msx/`）

- slang の `msx2` のランタイムの部品（グラフィック・VDP・`VDP_BLOAD`・PSG・スプライト・`STRIG` など）は、すべて `SLANG.DAT` に入っている。slangc の COM と同じに動くことは `tests/msx/test_msx_parts.py`（openMSX）で確かめている（`docs/msx-emulator.md`）。
- サンプル: `samples-msx/README.md`。`MSX2VDP.SL`（VDP で描く）、`MSX2PIC.SL` と `PIC.SC5`（絵のファイルを `VDP_BLOAD` で表示。`PIC.SC5` は `tools/msx/make_pic.py` で作ったお試しの絵で、BSAVE の形の別の絵に置き換えられる）、`MSXSPDRV.SL`（スプライトドライバ）、`MSX2SND.SL`（PSG で音階と効果音）、`MSXSPDR2.SL`（SCREEN 5 のスプライトドライバ `SPDRV2_`。slang の例 `MSXSPDRV2.SL` の写し）。MSX-DOS はファイル名の 9 文字目からを切り捨てるので、`MSXSPDRV2.SL` は `MSXSPDR2.SL` に名前を変えた。`DEMO.BAT` で順にコンパイルして実行する。
- サンプルのコメントは英語にしてある（X1 の `samples-x1/` と同じ扱い）。MSX のエディタはふつう ASCII しか表示できず、slang の例の日本語のコメント（UTF-8）は文字化けするためである。slang の例の写しはコードを 1 バイトも変えていない（足した 1 行を除く）。`tests/msx/test_msx_samples.py` が、`samples-msx/` の `.SL`・`.LIB`・`.BAT` の全部のバイトが ASCII で改行が CR LF であることと、コメントを取り除いた中身（`tests/sample_code.py` の `code_only`）の sha256 が SLANG-compiler `d0a2b10` の元のファイルのものと同じであることを確かめる（元の sha256 は `samples-msx/README.md`）。
- `#INCLUDE MSXGRP.LIB` などのライブラリは、ソースと同じフォルダに置く（本コンパイラはソースのフォルダだけを探す。slangc は slang の `include/` も探す）。`samples-msx/` には `MSXGRP.LIB` の写しを置いている。
- slang の例 `MSXSPDRV2.SL` は、そのままコンパイルできる。`#ASM` の 2 進数の `0b0101` の形（AILZ80ASM と同じ読み方。`docs/asm.md`）と、ランタイムの `SPDRV2_UPDATE` がプログラムの `#ASM` の表 `sprite_color_table` を参照すること（下の「ランタイムからプログラムの名前」）を、IDE の組み込みアセンブラとリンカが扱う（X1 版・Next 版も同じ）。

## 64KB メモリマップ（`src/msx/layout.inc`）

| アドレス範囲 | 内容 |
|---|---|
| `0000H〜00FFH` | DOS のページ 0 |
| `0100H〜1AFFH` | カーネル（`SLANG.COM` 本体） |
| `1C00H〜1DFFH` | `SLANG.DAT` 検査用の CRC テーブル（起動時に生成） |
| `1E00H〜1EFFH` | `K_XFER`（`SLANG.DAT` のヘッダ等） |
| `2000H〜3FFFH` | `CDATA_BASE`: コンパイラの変数とシンボルテーブル（X1 の `8000H〜9FD7H` と同じ内容） |
| `4000H〜5FFFH` | `COMP_BASE`: コンパイラ常駐部 |
| `6000H〜7FFFH` | `OVL_BASE`: オーバーレイ（ストレージからコピー） |
| `8000H〜BFFFH` | ページ 2: ストレージのセグメントを切り替えて使う領域。ウィンドウ `WIN_BASE` = `8000H` |
| `C000H〜C4FFH` | `CMX`（コンパイラ補助モジュール） |
| `C500H〜CBFFH` | `CMX` の 256 バイトキャッシュ × 7（出力・マップ・ソース各 1、ランタイムライブラリ 4） |
| `CC00H〜D3FFH` | コンパイラのスタック |
| `D400H〜D4FFH` | カーネルのスタック |

- **ページ 0・1・3 は DOS が割り当てたセグメントのまま使い、切り替えるのはページ 2 のみ**（マッパーサポートルーチンの `PUT_P2` を使用し、ポートを直接操作しない）。カーネル・コンパイラともにページ 2 には何も常駐させない。
- **スタックはページ 3 に置く。** 拡張 BIOS（`EXTBIO`）はスタックがページ 3 にあること、マッパーサポートの `ALL_SEG`・`FRE_SEG` はスタックがページ 0・2 に無いことを要求する（MSX-DOS 2 Program Interface Specification）。コンパイラはカーネル経由でこれらを呼ぶため、コンパイラのスタックもページ 3 に置く（ページ 0 に置いた試作では起動直後に暴走した）。
- 起動時に `(0006H)` が `TPA_MIN`（`D600H`）未満であれば起動を中止する（この検査と DOS のバージョン確認は、DOS が用意したスタックのまま行い、通ってから `K_STACK_TOP` へ切り替える）。openMSX の C-BIOS＋Nextor では `D906H`。

## ストレージ（`src/msx/kernel/STORE.ASM`）

- 8KB の論理ページ（`PG_*`、`PG_MAX` = 39）を、マッパーの 16KB セグメントに 2 ページずつ配置する。ページ p は「組 p ÷ 2 のセグメント」の前半（p が偶数）または後半（奇数）。
- **セグメントは、その組のページを最初に使う時点で `ALL_SEG`（ユーザーセグメント）により確保し**、終了時に `FRE_SEG` ですべて解放する。確保できない場合は `SLANG: not enough memory (the mapper).` を出力して終了する。HELLO のコンパイルで 12 セグメント（192KB）程度。
- 新しく確保したセグメントは 0 クリアしない（X1 の EMM と同様。コンパイラは書き込む前のページ内容に依存しない）。`SLANG.DAT` の各ページの残り（ビルド時に末尾の 0 を省略している）は読み込み時に 0 で埋める。
- ウィンドウ（`K_SMAP`）はページ 2 そのもの: 偶数ページのセグメントをページ 2 に割り当てると、そのページが `8000H` に現れる。コンパイラがウィンドウに出すページ（`PG_DATA`・`PG_MAP`・`PG_ASMFIX`・`PG_INC`）は偶数番号とする（ビルド時に検証）。`K_SREAD`・`K_SWRITE` 等が別のセグメントを割り当てた後は、ウィンドウのセグメントを割り当て直す。
- `K_FREAD`・`K_FWRITE`（ページとオフセット指定）は、対象セグメントをページ 2 に割り当て、そこへ直接 `_READ`・`_WRITE` する（実際の DOS で動作確認済み: テスト M6）。
- コンパイラの 1 バイト単位の読み書き（出力・マップ・ソーステキスト・SLB）は、X1 版と同じ 256 バイトキャッシュ経由（`src/common/compiler/XCACHE.inc`。X1 の `CX1` と共用）。オーバーレイは 8KB をコピーする。

## カーネル（`src/msx/kernel`）

- ジャンプテーブルは `src/kapi.inc` の番号どおり。コンパイラが使わないもの・MSX に無いものは `K_UNSUPPORTED`（`CF` = 1、`A` = `0FFH`）。
- 各エントリが保存するレジスタは X1 のカーネルと同じ（`CMX` が共用する X1 のコードがこれに依存する）。`K_SREAD`・`K_SWRITE`・`K_FOPEN`・`K_FCLOSE`・`K_FSYNC`・`K_PAGEFILL` は BC・DE・HL、`K_FREAD`・`K_FWRITE` は DE・HL を保存する。
- 画面: `K_PUTC`・`K_PUTS`・`K_PUTDEC` は DOS の標準出力（ハンドル 1、`_WRITE`）へ出力する（リダイレクト可能）。`13` は CR LF。`K_CLS` は何もしない（利用者の画面を消さない）。`K_GETKEY` は即座に戻る。
- ファイル: DOS 2 のファイルハンドル（`_OPEN`・`_CREATE`・`_CLOSE`・`_ENSURE`・`_READ`・`_WRITE`・`_SEEK`・`_DELETE`）。`K_FSYNC` は `_ENSURE`。
- コンパイラとの受け渡し: IDE 受け渡しブロック（`IDE_*`）を設定し、`IDE_MODE` = コンパイルのみ、`IDE_HOME` = カーネル（`COMP_KERNEL`）とする。コンパイラが `K_RUNCOMP` で戻ると、`K_FINISH` が `NAME.COM` を書き出す（`PG_OUT0` の `0100H` から `IDE_CODEEND` まで）。マップファイル名は受け渡しブロックの `IDE_MAPNAME`（msx のみ）で渡す。

## テスト

- **MSX-DOS 2 のテスト用エミュレータ（`tests/msx/msxmachine.c`、`tests/msx/test_msx_cli.py`）:** ROM を使わない仮想マシンモデル（マッパー、BDOS、`EXTBIO` とマッパーサポート、ホストのフォルダ上のファイル、障害の注入、キーボードのマトリクス、DOS 自身による中断、指定した番地に来た時刻の記録）。スタック位置の規則も検査する。`SLANG` でコンパイル・実行し、使い方・拒否・失敗時の動作・後始末（セグメントがすべて解放され、ページ 2 が元に戻ること）・速度（オーバーレイの読み込み回数と 3.58MHz 換算の所要時間）・Ctrl+C での中断（各段階の途中で押して 0.35 秒以内に止まること、終了コードが CTRL+C で 9EH・CTRL+STOP で 9FH になること、他のキーでは止まらないこと、キーを見る間隔の最長、前回の出力に触れないこと、DOS 自身の中断で書きかけを残さないこと）を確認する。Next の言語テストのソース（X1 版 `test_x1_language.py` と同じ方法で収集）を、slangc `-E msx2` の COM とともにテスト用エミュレータで実行して比較する（両者のコードの配置は同じではないため、ラベルの番地をコードとして実行するソース 1 件は除く。`NOT_MSX2`）。
- **実際の DOS（`tests/msx/test_msx_emu.py`）:** M6（DOS 2 の呼び出しの確認: `tests/msx/dos2probe.asm`）、M7（Nextor 上で `SLANG` を実行し、テスト用エミュレータと同一バイトの COM が生成され、動作すること。フォルダ・`#INCLUDE`・`PATH` 経由の実行）、M8（コンパイルの途中でキーボードのマトリクスの CTRL+C・CTRL+STOP を押して止まり、COMMAND2 が `*** Ctrl-C pressed`・`*** Ctrl-STOP pressed` と表示すること。表示は COMMAND2 がフロッピーから自身を読み直した後で、押してから 240 フレーム以内。2026-12-14 は 138〜143 フレーム。前回の出力に触れず、続けてコンパイルできること）、M9（`SLANG MSXSPDRV2` を拒否し、`MSXSPDRV.COM` を作らないこと）。
- **MSX の部品（`tests/msx/test_msx_parts.py`）:** VDP・`VDP_BLOAD`・PSG ドライバ・スプライトドライバ・`STRIG` などを使うソースを、slangc と本コンパイラでそれぞれ COM にして openMSX で実行し、VRAM・VDP のレジスタとパレット・PSG のレジスタ・画面・H.TIMI が同じになることを確かめる（`docs/msx-emulator.md`）。
- **ランタイムからプログラムの名前:** ランタイムの断片が参照するプログラムの名前（ランタイムのソースの `!name`、SLB の外部参照の種別 3）は、プログラムの関数か、`#ASM` のラベル・`EQU` につなぐ（`LINK.ASM` の `C_EXT_USER`。X1 版・Next 版と同じ）。ただし `#MODULE` のあるプログラム（Next 版）では、これまでどおり関数だけをつなぐ。`#MODULE` の後に書いた `EQU` がモジュールの中のラベルを指すことがあり、モジュールの検査ではそれを見つけられないためである。slang の `SPDRV2_UPDATE` は `!sprite_color_table` で、プログラムの `#ASM` の色の表を読む。`CONST ASM` や変数の名前、定義の無い名前は、`The runtime needs a function that is not defined` で止まる。テスト: `test_msx_cli.py` の `RuntimeToLabels`（`LD DE,nn` に表のアドレスが入ること）、`test_msx_parts.py` の部品 5（2）。
- **速度（2026-12-11、テスト用エミュレータ、SLANG-compiler `f5cc04b`）:** HELLO のコンパイルで 3.7 秒（3.58MHz 換算）。うち `SLANG.DAT`（76KB）の検査（CRC と各ページの残りの 0 埋め）が約 1.25 秒、オーバーレイと 256 バイト単位のコピーが約 1.0 秒。8MHz（OneChipBook）では約半分。テストは全体が 4.0 秒未満、検査が 1 バイトあたり 64 クロック未満（`SLANG.DAT` の大きさに比例するため）、256 バイト単位の読み込みが 230 回以下であることを確かめる。`113ceb1` では `SLANG.DAT` が 68KB で、HELLO は 3.5 秒だった（VDP の部品の分だけ検査が長い）。
  - `SLANG.DAT` の検査は毎回、全項目の CRC-16 を計算する。CRC は表を引く形で、8 バイトずつまとめて繰り返す（1 バイト 55 クロック。以前の 1 バイトずつの形では 92 クロックで、検査に約 1.9 秒かかっていた）。値は `tools/build.py` の `crc16` と同じで、`SLANG.DAT` の形式は変わらない。
  - ランタイムライブラリは、256 バイトのキャッシュを 4 つ使って読む（`CMX` の `M_SLBBYTE`。入れ替えは LRU）。リンクはライブラリの目次と各断片の記録の間を行き来するため、キャッシュが 1 つ（X1 版と同じ）では同じブロックを何度も読み直していた（HELLO で 597 回。読むブロックは 41 個）。4 つで HELLO の 256 バイト単位の読み込みは 606 回 → 208 回、35KB のソースでは 1,170 回 → 594 回。
