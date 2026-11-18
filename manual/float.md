# FLOAT（24 ビットの浮動小数点）

SLANG IDE の FLOAT は 3 バイトの小数です。PC 版の slangc と同じ形、同じランタイムを使うので、ふつうの使い方では slangc でビルドしたものと同じ値になります。

言語の全体は [language.md](language.md) にあります。

## 例

```
VAR FLOAT X, FLOAT Y;
VAR W;

SQ:FLOAT(FLOAT A)
BEGIN
  RETURN A * A;
END;

MAIN()
BEGIN
  X = 1.5;
  Y = SQ(X) + 2;           // 4.25（整数の 2 は FLOAT にしてから足す）
  PRINT(FL$(Y), /);        // 4.25
  W = Y;                   // 4（整数に入れると 0 の側へ切り捨て）
  W = FTOI(Y * 10.0);      // 42
END;
```

## 形

- 3 バイトです。アドレスの順に L、H、A。A は符号（bit 7）と指数（7 ビット、かたより 63）、HL は頭の 1 を除いた仮数（16 ビット）です。A AND 7FH が 0 なら 0 です。
- 有効数字は 10 進で約 5 桁、表せる大きさは約 2^−62〜2^64 です。
- 実行中の値は AHL レジスタに置きます（関数の戻り値も AHL）。

## 宣言

```
VAR FLOAT X;            グローバル・関数の中・静的（関数の BEGIN の前）
FLOAT Y;  %% Z;         グローバルだけ（VAR を書かない形）
ARRAY FLOAT A[10];      要素も 3 バイト。添字 2 つも書ける
VAR FLOAT P[];          間接変数（要素が FLOAT。P 自身はアドレスで 2 バイト）
F:FLOAT(FLOAT X, W, FLOAT Q[])   引数と戻り値
```

- 型はカンマを越えません（`VAR FLOAT A, B` の B は WORD です）。2 つとも FLOAT にするなら `VAR FLOAT A, FLOAT B` と書きます。
- ローカルの FLOAT と、引数の `FLOAT X` は 3 バイトです。`FLOAT Q[]` はアドレス（2 バイト）で、呼ぶ側は配列のアドレスを渡します。
- 初期値:
  - `VAR FLOAT X = 1.5;`、`VAR FLOAT X = 3;`（整数は符号付きとして変換します）。
  - `ARRAY FLOAT A[2] = {1.5, 40000, -2.0};`（並びの中の整数は符号なしとして変換します）。足りない要素は 0 です。
  - 並びの中や初期値では、FLOAT の計算はできません（`A FLOAT CONST must be one number`）。
  - `CONST PI = 3.14159; VAR FLOAT X = PI;` のように、小数の `CONST` の名前は書けます。

## 小数の定数

- 形は「数字 `.` 数字」だけです（`1.5`、`0.001`、`12.0`）。`1.`、`.5`、`1E3` は小数になりません（エラーか、別の字句になります）。
- 3 バイトへの変換は、10 進から正確に行います。
- 有効数字が 16 桁以上の定数は、コンパイラの画面に `Warning: FLOAT constant with 16 or more digits` と出ます（コンパイルは続きます）。PC 版とは最後のビットが違うことがあります。
- 数字は合わせて 40 桁までです（越えると `Bad number`）。
- 2^64 以上は無限大、2^−62 未満は 0 になります。

## 計算

| 書き方 | 結果 |
|---|---|
| `+ - * /`、単項の `-` | FLOAT（片方が整数なら、整数を符号付きとして FLOAT にする） |
| `== <> != < > <= >=` | 整数の 0 か 1 |
| `= += -= *= /=` | FLOAT の変数には FLOAT で、整数の変数には `FTOI` で入れる |
| `FTOI(x)` | 0 に向けて切り捨てた整数（−32768〜32767 で頭打ち） |

- 整数の変数・要素・`MEM[]` に FLOAT を入れると、`FTOI` がかかります（`W = 2.7` は 2）。
- 比べるときは、仮数の下 2 ビットほどの違いを等しいとみなします。
- 定数どうしの `+ - * /` は、正確な結果が 3 バイトで表せるときだけ、コンパイルのときに計算します（`1.5 + 2.25` は 3.75）。表せないとき（`1.0 / 3.0`、`0.1 + 0.2` など）は、実行のときに計算します。どちらでも値は同じです。
- `.*.` は `*` と同じ演算子なので、FLOAT の掛け算になります。

### 書けないもの（`FLOAT cannot be used here`）

整数が要る所に FLOAT を書くと、エラーになります。

- 演算子: `MOD` `AND` `OR` `XOR` `<<` `>>`、符号付きの `./.` `.MOD.` `.<.` など、`NOT` `CPL` `HIGH` `LOW`、`&&` `||`、`++` `--`。
- 条件: `IF F`、`WHILE F`、`UNTIL F`、`F ? a : b`（比べた結果なら書けます: `IF F > 0.0`）。
- FOR の変数、CASE の式、添字、`MEM[F]` のアドレス、`PORT[]`、MACHINE の引数。
- `PRINT(F)`。`PRINT(FL$(F))` と書きます。
- 整数の定数が要る所（配列の大きさ、`#IF`、`ORG`、`WORK`）に、FLOAT の `CONST` は書けません。

## CONST

- `CONST X = 1.5;`、`CONST Y = -0.25;`（関数の中の `CONST` も）は FLOAT の CONST です。
- 小数部が 0 で −32768〜65535 のもの（`CONST N = 2.0;`）は、整数の CONST になります。`ARRAY A[N]` に使えます。
- 右辺は数 1 つ（と `-`）だけです。`CONST X = 1.5 * 2.0;` や `CONST Z = Y + 1;`（Y が FLOAT）は `A FLOAT CONST must be one number` になります。

## 関数

- `F:FLOAT(...)` は FLOAT を返します。`RETURN 3` のような整数は、FLOAT にして返します。
- 引数が `FLOAT X` なら、整数を渡すと FLOAT にします。
- 整数の引数に FLOAT を渡すと `Cannot pass FLOAT value to non-FLOAT parameter`、FLOAT でない関数から FLOAT を返すと `Cannot return FLOAT from non-FLOAT function` になります。`FTOI` で変換してください。
- 定義より前でも呼べます。
- 引数は合わせて 16 バイトまでです（FLOAT は 3 バイト、ほかは 2 バイト。FLOAT なら 5 つ、FLOAT 4 つと WORD 2 つ、など）。越えると、定義の行で `Parameters take more than 16 bytes` になります。

## 表示とライブラリの関数

- `PRINT(FL$(x))`: x を表示します（有効数字 5 桁まで。`0.41` は `.41`、とても大きい数・小さい数は指数で出ます）。x が整数なら、FLOAT にしてから出します。
- ライブラリの FLOAT の関数を、名前で呼べます（[library.md](library.md)）。
  - 引数 1 つ: `FSQRT` `FSIN` `FCOS` `FTAN` `FATAN` `FASIN` `FACOS` `FLOG` `FLOG2` `FLOG10` `FEXP` `FPOW2` `FPOW10` `FABS` `FSINH` `FCOSH` `FTANH` `FASINH` `FACOSH` `FATANH`。
  - 引数 2 つ: `FPOW(x, y)`（x の y 乗）、`FLOGY(x, y)`（y を底とする x の対数）。
  - 引数なし: `FRAND()`（乱数）。
  - 引数は FLOAT にして渡します（`FSIN(0)` の 0 も 0.0 になります）。
  - `ITOF(n)`（符号付き）と `UTOF(n)`（符号なし）は、整数を受け取って FLOAT を返します。

## PC 版（slangc）との違い

ふつうの書き方では、同じ値になります（`F += 1.0`、グローバルの `VAR FLOAT H = 1.5;`、`VAR FLOAT X = 3;`、`FL$(5)`、`W = F < G`、`FSIN(0)`、`FPOW`・`FLOGY` も同じ結果です）。

SLANG IDE は、次の書き方をエラーにします（結果がはっきりしないのを避けるためです。slangc は通すことがあります）。

| 書き方 | SLANG IDE |
|---|---|
| `PRINT(F)` | エラー（`FL$(F)` を使う） |
| `IF F` / `WHILE F` | エラー（`IF F != 0.0` と比べる） |
| `F MOD 2.0`、`F AND 1`、シフトなど | エラー |
| `F++` / `F--`、FLOAT の FOR | エラー |
| 引数が 16 バイトを越える関数 | 定義の行でエラー |
| `.51`（頭の 0 が無い小数） | エラー（`0.51` と書く） |
| `CONST X = 1.5 * 2.0`（FLOAT の式の CONST） | エラー（数 1 つにする） |

- `IF -1.0 < 0.0` のような FLOAT の定数どうしの比べは、SLANG IDE ではいつも FLOAT として比べます（真）。
