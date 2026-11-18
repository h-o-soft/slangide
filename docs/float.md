# FLOAT（24 ビット浮動小数点）

実機版の FLOAT は、slangc（クロスコンパイラ）と同じ形（f24）で、同じランタイム（libfloat）を使う。ふつうの使い方では、slangc で組んだものと同じ値になる。slangc の FLOAT には不具合がいくつかあり、実機版はそこに合わせず、仕様書どおりに動く（`docs/language-diff.md` の「FLOAT」）。

## 形

- 3 バイト。番地の順に L、H、A。A は符号（bit 7）と指数（7 ビット、かたより 63）、HL は頭の 1 を除いた仮数（16 ビット）。A AND 7FH が 0 なら 0。
- 実行時の値は AHL に置く（関数の戻り値も AHL）。

## 宣言

```
VAR FLOAT X;            大域・関数の中・静的（関数の BEGIN の前）
FLOAT Y;  %% Z;         大域だけ（VAR を書かない形）
ARRAY FLOAT A[10];      要素も 3 バイト。添字 2 つも書ける
VAR FLOAT P[];          間接変数（要素が FLOAT。P 自身は番地で 2 バイト）
F:FLOAT(FLOAT X, W, FLOAT Q[])   引数と戻り値
```

- 型はカンマを越えない（`VAR FLOAT A, B` の B は WORD）。slangc と同じ。2 つとも FLOAT なら `VAR FLOAT A, FLOAT B`。
- 局所の FLOAT は IY フレームに 3 バイト。引数 `FLOAT X` も 3 バイト。`FLOAT Q[]` は番地（2 バイト）で、呼ぶ側は配列の番地を渡す。
- 初期値:
  - `VAR FLOAT X = 1.5;`、`VAR FLOAT X = 3;`（整数は符号付きで変換）。
  - `ARRAY FLOAT A[2] = {1.5, 40000, -2.0};`（整数は符号なしで変換。slangc と同じ）。足りない要素は 0。
  - 並びの中で FLOAT の演算はできない（「A FLOAT CONST must be one number」）。

## 小数の定数

- 形は「数字 `.` 数字」だけ（`1.5`、`0.001`、`12.0`）。`1.`、`.5`、`1E3` は小数にならない（エラーか、別の字句）。slangc と同じ（ただし slangc は `.51` を整数 51 にする。実機版はエラー）。
- 3 バイトへの変換は、10 進から正確に行う。有効数字 15 桁以下なら、slangc の出すものとビット単位で同じ（試験 F4 が 1,000 個の乱数の定数で確かめる）。
- 有効数字 16 桁以上の定数は、コンパイルの画面に「Warning: FLOAT constant with 16 or more digits」と出る（コンパイルは続く。プログラムが動き始めると画面は消える）。slangc は double を通して二度丸めるので、最後のビットが違いうる。例: `1.0000076293945312` は実機版では 1、slangc では 1+2^−16。
- 数字は合わせて 40 桁まで（越えると「Bad number」）。
- 2^64 以上は無限大、2^−62 未満は 0 になる（slangc と同じ）。

## 演算

| 書き方 | 結果 |
|---|---|
| `+ - * /`、単項の `-` | FLOAT（片方が整数なら、整数を符号付きで FLOAT にする） |
| `== <> != < > <= >=` | 整数の 0 か 1 |
| `= += -= *= /=` | FLOAT の変数には FLOAT で、整数の変数には FTOI で入れる |
| `FTOI(x)` | 0 に向けて切り捨てた整数（−32768〜32767 で飽和） |

- 整数の変数・要素・`MEM[]` に FLOAT を入れると FTOI（`W = 2.7` は 2）。
- 比較は libfloat の `f24cmp` で、仮数の下 2 ビットほどの違いは等しいとみなす（slangc と同じ）。
- 定数どうしの `+ - * /` は、正確な結果が 3 バイトで表せるときだけコンパイル時に計算する（`1.5 + 2.25` は 3.75）。表せないとき（`1.0 / 3.0`、`0.1 + 0.2`、範囲を越えるもの）は実行時に計算する。slangc と同じ規則。

### 書けないもの（「FLOAT cannot be used here」）

整数が要る所に FLOAT を書くとエラー。
- 演算子: `MOD` `AND` `OR` `XOR` `<<` `>>`、符号付きの `./.` `.MOD.` `.<.` など、`NOT` `CPL` `HIGH` `LOW`、`&&` `||`、`++` `--`。（`.*.` は `*` と同じ演算子なので、FLOAT の掛け算になる。）
- 条件: `IF F`、`WHILE F`、`UNTIL F`、`F ? a : b`。
- FOR の変数（FLOAT の変数は FOR に使えない）、CASE の式、添字、`MEM[F]` の番地、`PORT[]`、MACHINE の引数。
- `PRINT(F)`（`PRINT(FL$(F))` と書く）。
- 整数の CONST が要る所（配列の大きさ、`#IF`、ORG、WORK）の FLOAT の CONST。

## CONST

- `CONST X = 1.5;`、`CONST Y = -0.25;`（関数の中の CONST も）は FLOAT の CONST。
- 小数部が 0 で −32768〜65535 のもの（`CONST N = 2.0;`）は整数の CONST になる（slangc と同じ）。`ARRAY A[N]` に使える。
- 右辺は数 1 つ（と `-`）だけ。`CONST X = 1.5 * 2.0;` や `CONST Z = Y + 1;`（Y が FLOAT）は「A FLOAT CONST must be one number」。

## 関数

- `F:FLOAT(...)` は AHL で返す。`RETURN 3` のような整数は FLOAT にして返す。
- 引数が `FLOAT X` なら、整数を渡すと FLOAT にする。
- 整数の引数に FLOAT を渡すと「Cannot pass FLOAT value to non-FLOAT parameter」、FLOAT でない関数から FLOAT を返すと「Cannot return FLOAT from non-FLOAT function」（slangc と同じ。FTOI で変換する）。
- 定義より前でも呼べる（先読みが引数の型と戻り値の型を知っている）。
- 引数は合わせて 16 バイトまで（FLOAT の値は 3 バイト、ほかは 2 バイト。FLOAT なら 5 つ、FLOAT 4 つと WORD 2 つなど）。越えると、定義の行で「Parameters take more than 16 bytes」。呼ぶ側は IY+70H から 8 ビットの変位で引数を置くため（slangc も同じ置き方で、越えた分は IY−128 の側へ書いてしまう）。

## 表示とランタイムの関数

- `PRINT(FL$(x))`: x を表示する（有効数字 5 桁まで。`0.41` は `.41`、とても大きい・小さい数は指数で出る。libfloat の `PFLOAT`）。x が整数なら FLOAT にしてから出す。
- ランタイムの FLOAT の関数を名前で呼べる: `FSQRT` `FSIN` `FCOS` `FTAN` `FATAN` `FASIN` `FACOS` `FLOG` `FLOG2` `FLOG10` `FEXP` `FPOW2` `FPOW10` `FABS` `FRAND()` `FSINH` などと、2 引数の `FPOW(x, y)` `FLOGY(x, y)`。
  - 引数は FLOAT にする（`FSIN(0)` の 0 も）。1 つ目は AHL、2 つ目は CDE。
  - `ITOF(n)`（符号付き）と `UTOF(n)`（符号なし）は、整数を受け取って FLOAT を返す。

## コンパイラの中（`docs/compiler.md`）

- FLOAT の処理の大半は、コンパイラの 5 枚目のページ（PG_COMP4、`src/compiler/FLOAT.ASM`）にある。
- 小数の定数の変換と畳み込みは、32 バイトの整数で正確に行う（libfloat は使わない）。
