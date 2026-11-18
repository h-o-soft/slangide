# 試験

## 動かし方

リポジトリのルートで実行する。

```sh
AILZ80ASM=/path/to/AILZ80ASM SLANG_HOME=/path/to/SLANG-compiler python3 -B -m unittest discover -s tests -v
```

- 試験は最初に `tools/build.py` で `build/test/` へ組み立て、続けて `tests/machine.c` を C コンパイラ（`cc`。`CC` で変更可）で共有ライブラリにする。
- 必要なもの:
  - Python 3.9 以降（標準ライブラリのみ）
  - AILZ80ASM 1.0.31
  - SLANG-compiler の取り出し（`SLANG_HOME`）と、そこで組んだ slangc（下）。`SLANG_HOME` が無いと、試験は名前を出して止まる
  - C コンパイラ
- 組み立て先は `SLANGIDE_BUILD` で変えられる。

## モデルで分かること・分からないこと

`tests/machine.c` は、Next の一部だけを真似た小さなモデルである。NextZXOS の ROM を動かしているのではない。

**真似ているもの**
- MMU（NextReg $50〜$57）と NextReg の読み書き
- パレット
- キー行列（ポート FE）
- IDE_BANK（M_P3DOS 経由のページ確保と解放）
- RST 08H のファイル API（F_OPEN、F_CLOSE、F_READ、F_WRITE、F_SEEK、F_UNLINK、F_RENAME、F_MKDIR、M_DOSVERSION）。ファイル名は一時ディレクトリへ写像する。`C:/SLANGIDE` フォルダが無い状態も作れる（`nx_slangide_folder(0)`。その名前は error 17 になり、F_MKDIR で作られる）。
- RST 10H（文字出力を記録する）
- フレーム割り込み（56 万 T ステートごと）

**呼び出しごとに確かめること（ホスト呼び出しの約束）**
- RST 08H と RST 10H のたびに、MMU0/1 が ROM であること。
- MMU2、MMU3、MMU6、MMU7 が起動時のホストのページであること。
- IY が 5C3AH であること。
- 破られると、試験は失敗する。

**ユーザーのプログラムの実行と戻りで足したこと**
- 7FFD と 1FFD のラッチ。7FFD に書くと、Next と同じく MMU6/7 も切り替わる。
- 決めた PC での割り込みの注入と、自然なフレーム割り込みの停止。
- 「n 回目の呼び出しを失敗させる」故障注入（`nx_fail_hook`）。
- 実行した命令の番地の記録（`nx_trace`）。
- IDE の呼び出し（ゲートが MMU4 にあるとき）では、sysvars とラッチまで厳しく確かめる。
- ユーザープログラムの呼び出しでは、単独の NEX と同じ条件だけを確かめる（MMU0〜3）。

**カーネルの試験（`test_kernel.py`）**
- 試験用のユーザープログラム `tests/programs/*.ASM` を、`lib/zxn_ide.asm` と一緒に組み立てて走らせる。
- 試験の番号は R1〜R12。
- zxn の本物のファイル断片の代わりに、`tests/programs/STANDIN.inc` を使う。本物は、libpack ができてからつなぐ。

**libpack の試験（`test_libpack.py`）**
- `tools/libpack.py` の L1〜L5。zxn の全断片を 1 回パックして使う（初回は約 90 秒。`build/cache/` に入力のハッシュで残す）。
- 小さな断片を一時ディレクトリに書いて、拒否する形と再配置の正解を確かめる。
- slangc（下記）があれば、HELLO と game_nomusic のランタイムの大きさを比べる（10% 以内）。無ければ飛ばす。

**ea11082 の取り込みで足したこと**
- `nx_rom_poke`: ROM（ふだんは HALT だけ）に、ROM の処理の代わりを置く（次の `nx_init` まで）。`test_runtime.py` は、`GETC` が呼ぶ KEY_SCAN・KEY_TEST・KEY_CODE の代わりを置き、KEY_CODE が CAPS LOCK として読むバイト（(IY+30H)）を返させる。
- `nx_watch_also`: PRT のほかに、番地とページの組を 4 つまで見る（`nx_watch` で消える）。slang の NEX は、モジュールの中に自分の PRT を持つことがある（`M._mN.sym`）。窓の番地は同じでもページが違えば別のコードなので、そのページが窓に付いているときだけ数える。

**エディタの描画で足したこと**
- `nx_cycles`: それまでの T ステートの数（28MHz の 1 フレームは 56 万 T）。`test_draw.py` が、キー 1 つの描き直しと、押し続けたキーの繰り返しの間隔を測る。
- `test_draw.py` は、エディタの画面（字と色）を、Python で書いた前の描き方の答えと全部比べる。8K の境目、ギャップ、CR LF の分かれ目、テキストの終わり、横の送り、満杯（ギャップ 0）を通る。`E_NEXTLINE` はモデルで直接呼び、答えと比べる。

**分からないこと**
- 実際の NextZXOS ROM の動き
- SD カードの速さ（モデルの SD は 1 バイト 40 T ステートの見なし値。フレーム数に意味はない）
- 画面の実際の見え方
- 実機のキー

これらは、実 ROM のエミュレータか実機で確かめる。

## 移し入れたもの

- `tests/vendor/`: Z80 CPU エミュレータ（superzazu/z80、Nicolas Allemand、MIT）。LSX-Dodgers Next の `next/tests/vendor/` から、変更せずに写した。SHA-256 は `tests/vendor/README.TXT` のとおり。
- `tests/machine.c`: LSX-Dodgers Next の `next/tests/machine.c`（MIT）をもとに書き直した。
- `tools/font.py`: LSX-Dodgers Next の `next/font.py`（MIT）を写した。エディタの印（9 番の TAB、13 番の行末）を足した。

## 基準比較に使う slangc

- `$SLANG_HOME/src/SLANGCompiler.CLI/bin/Release/net8.0/slangc`（`SLANGC` で場所を変えられる）
  - slang の main 7a5c4a2（2026-11-13。#289 のライセンスの表示まで。ea11082 との差はライセンスの文と、`libfloat.asm`・`libcompress.asm` の頭の注釈だけで、SLB と NEX はバイトで同じ。ea11082 は #286 の `GETC`・`FREAD`・`FWRITE`、#287 の 4000H の窓を断る、#288 のモジュールが本体の名前を借りる、を含む。`#MODULE` の試験は同じ木の `slangbuild` も使う。`#MODULE` は de605f8（#283〜#285 の `#MODULE $addr PAGE n`、`slangbuild --emit nex`、`ZXN_MODULE`）、#281 までは b9ecaea、見本を作っていた間は df24e85、`__NOROM` は e99183d、`__LOWRAM` の初めは 26d87d3）を `git archive` で取り出し、その外で `dotnet build -c Release` したもの（パッケージは手元のキャッシュから）。SLANG-compiler の作業ツリーには触っていない。
  - `SLANG_HOME` は同じ取り出しの最上位。IDE のランタイムの元（`$SLANG_HOME/runtime`）と、試験が読む slang の見本（`$SLANG_HOME/examples/zxn`）も同じ木。
  - それより前は main 0aeeaf7（FLOAT のとき）、main 612d67c、2014db3 の順。
- コンパイラから `#ASM` までの比較は、はじめ別の作業ツリー（SLANG-compiler-prfix、99a8109）の組み立てで行った。main に合わせ直したときに変わったもの（シフトの回数、エスケープ `\N` `\0`、関数の中の CONST など）は `docs/language-diff.md` に書いた。
- 使い方: `DOTNET_ROOT=~/.dotnet`、`SLANG_HOME` を上のとおりにして `-E zxn` で組む。slangc が無ければ、比較の試験を飛ばす。

**コンパイラの試験（`test_compiler.py`）**
- 実機コンパイラを、L（SOURCE.SL をテキストにする）と C（コンパイルして実行）で動かす。
- 試験の番号は C1〜C7、C2b（WORD/BYTE の範囲）、C2c、R11。
- C1 は、同じソースを slangc でも組んで RUN.BIN として走らせ、ランタイムの PRT に渡った文字の並びを比べる（モデルの `nx_watch`）。記録は RT_LAUNCH から RT_RETURN まで（その前後はゲートが同じ番地を通るため）。
- モデルに Z80N の PIXELAD（ED 94）を足した（PRT が使う）。移し入れた Z80 コアは変えていない。
