# MZ-2500 のサンプル（slash 用 slc）

MZ-2500 の slash の上で、`slc` でコンパイルして動かすサンプルです。使い方は MZ-2500 版のマニュアル（配布 ZIP の `README.md`）を参照してください。`slc` と同じディスク（配布 ZIP の `SLANG.D88`）に入っています。

コンパイルは、サンプルのあるディレクトリで `./slc NAME.SL` と入力します。`NAME.OBJ` ができたら、`./NAME.OBJ` で実行します。ディスクは、コピーして書き込める状態で使ってください。`slc` は同じ名前のファイルを上書きしないので、ディスクにはビルド済みの OBJ を入れていません。

## まず試すもの

| ファイル | 中身 | 終わり方 |
|---|---|---|
| `HELLO.SL` | `HELLO, WORLD!` と、1〜9 の 2 乗を表示する | キーを押す |
| `MZCHECK.SL` | `#ASM` の機械語と浮動小数点（`FLOAT`）を 1 本で試し、`FLOAT PASS` を表示する | キーを押す |
| `MZMOD.SL` | `#MODULE` で、2 つのモジュールを同じアドレス（C000H）に置いて切り替える。`FIRST=1`・`SECOND=3`・`AGAIN=2 TOTAL=41` を表示する。`MZMOD.OBJ` と一緒に `MZMOD.M00`・`MZMOD.M01` ができる | キーを押す |

```
./slc HELLO.SL
./HELLO.OBJ
```

## ファイル・グラフィック・PCG の例

| ファイル | 使うライブラリ | 中身 | 終わり方 |
|---|---|---|---|
| `MZFILE.SL` | `MZFILE.LIB` | ファイル `MZ.TXT` を新しく作り、書いた 3 バイトを読み戻して照合し、`FILE PASS` を表示する。`MZ.TXT` があるときは上書きせず、`MZ.TXT EXISTS` を表示する | すぐ終わる |
| `MZGRAPH.SL` | `MZGRAPHIC.LIB`・`MZIOCS.LIB` | 320 × 200 ドット・16 色のグラフィックに、線と四角を描く | キーを押す（画面を消して戻る） |
| `MZ640.SL` | `MZGRAPHIC.LIB`・`MZIOCS.LIB` | 640 × 400 ドット・16 色で、外周の白い枠、16 色の帯、縦横の 1・2・4 ドット幅の縞を描く。**グラフィック VRAM が 128KB 必要**です | キーを押す（画面を消して戻る） |
| `MZPCG.SL` | `MZPCG.LIB`・`MZIOCS.LIB` | 80 桁 25 行にして、PCG で定義した 8 × 8 の顔を表示する。文字コード 40H の PCG は、終わった後も定義したまま残る | キーを押す |
| `MZCAR.SL` | `MZPCG.LIB`・`MZIOCS.LIB` | 40 桁 25 行の画面を、カラー PCG で描いた 2 台の車が時計回りに走る。車は 8 × 8 の PCG 4 文字で、進む向きに合わせて上・右・下・左の形に切り替わる。40H〜60H の PCG は、終わった後も定義したまま残る | キーを押す（80 桁に戻る） |

ライブラリは、サンプルと同じディレクトリに置きます。`#INCLUDE` は、カレントディレクトリからファイルを読むからです。

```
./slc -v MZGRAPH.SL
./MZGRAPH.OBJ
```

ライブラリの出典とライセンスは `NOTICE.TXT` にあります。

## 大きなプログラムの例

`#MODULE` で、主記憶の 64KB を超えるプログラムを作る例です。限界近くまで使うので、コンパイルに時間がかかり、空きの多いディスクが要ります。

| ファイル | 中身 | コンパイル | 終わり方 |
|---|---|---|---|
| `MZBIG.SL` | 本体と 8 つのモジュールに 8,000 バイトずつの表を置き、それぞれの合計を照合する。`72000 BYTES PASS` を表示する | `./slc -v MZBIG.SL` | キーを押す |
| `MZMAX.SL` | 32 のモジュール（PAGE 0〜31）をすべて使い、順に実行して照合する。`32 MODULES PASS` を表示する | `./slc -ve MZMAX.SL`（EMM が要る） | キーを押す |
| `MZLIM.SL` | 本体（31KB）と 32 のモジュール（8KB ずつ）を上限まで使い、すべての表を照合する。`MAIN PASS`・`32 PAGES PASS` を表示する | `./slc -ve MZLIM.SL`（EMM が要る） | キーを押す |

- 実行するときは、`NAME.OBJ` と、一緒にできた `NAME.M00`〜`NAME.M31` を同じディレクトリに置きます。
- `./NAME.OBJ -d` と実行すると、モジュール用のメモリを 1 ブロック（8KB）だけ使います。モジュールを切り替えるたびにディスクから読み直すので、メモリが少ないときの動作を試せます。
- `-ve` は、コンパイルの途中でモジュールを `EMM:` に一時的に退避します。前もって初期化した `EMM:` が要ります（マニュアルの「EMM: を使う（-ve）」）。

## 出典

- `MZCHECK.SL`・`MZMOD.SL`・`MZBIG.SL`・`MZMAX.SL`・`MZLIM.SL`・`MZFILE.SL`・`MZGRAPH.SL`・`MZ640.SL`・`MZCAR.SL` と、`MZFILE.LIB`・`MZGRAPHIC.LIB`・`MZPCG.LIB`・`MZIOCS.LIB`・`MZPCG.SL` は、issaUt さんが MZ-2500 版のために作成したものです。ライブラリと `MZPCG.SL` は、slash と SLANG-compiler のファイルを元にしています（`NOTICE.TXT`）。
- `HELLO.SL` は、Next 版の `HELLO.SL` を MZ-2500 用に書き直したものです。
