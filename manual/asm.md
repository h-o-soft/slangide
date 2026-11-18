# #ASM（インラインアセンブラ）

`#ASM` から `#END`（`#ENDIF` でもかまいません）までの行は、SLANG IDE のコンパイラの中のアセンブラがアセンブルし、その場所に機械語を置きます。書き方は、PC 版の slangc が使うアセンブラ AILZ80ASM に合わせてあります。ただし、受け付けるのはその一部です（下の「書けないもの」）。

言語の全体は [language.md](language.md) にあります。

## 例

```
VAR BYTE COUNT:BYTECOUNTER;      // #ASM のラベルの場所の変数

MAIN()
BEGIN
  BUMP();
  BUMP();
  PRINT(COUNT, /);               // 2
END;

BUMP()
BEGIN
#ASM
  LD A,(BYTECOUNTER)
  INC A
  LD (BYTECOUNTER),A
#END
END;

#ASM
BYTECOUNTER: DB 0
#END
```

## 置ける場所

- グローバル（宣言の間）: その位置に置きます。データやルーチンを置くのに使います。
- 関数の中（文の間）: その位置に置きます。実行はそのまま流れ込み、`#END` の後ろの文へ続きます。
- `#INCLUDE` で読み込んだファイルの中でも同じです。偽の `#IF` の中の `#ASM` はアセンブルしません。
- `#ASM` の中には、`#IF` や `#INCLUDE` などの指令は書けません（`Not supported in #ASM`）。

## 行の形

```
ラベル: 命令 オペランド, オペランド ; コメント
ラベル  命令 ...       行の頭（1 文字目）から書いた名前は、':' が無くてもラベル
        命令 ...       行の頭に空白があるとき、最初の語は命令
.loc:   DJNZ .loc      '.' で始まる名前はローカルラベル（直前のふつうのラベルに属する）
名前 EQU 式
```

- 名前の大文字と小文字は区別しません（`Foo:` を `JP FOO` で呼べます）。
- 1 行は 255 文字まで、名前は 32 文字までです（それより長い分は捨てます）。
- レジスタや条件の名前（`A` `B` `C` `D` `E` `H` `L` `I` `R` `F` `AF` `BC` `DE` `HL` `SP` `IX` `IY` `NZ` `Z` `NC` `PO` `PE` `P` `M`）は、ラベルの名前に使えません。

## 命令

- Z80 の命令はすべて書けます。`SLL r` も書けます。
- Z80N（ZX Spectrum Next）の追加命令: `SWAPNIB` `MIRROR A` `TEST n` `BSLA/BSRA/BSRL/BSRF/BRLC DE,B` `MUL D,E` `ADD HL/DE/BC,A` `ADD HL/DE/BC,nn` `PUSH nn` `OUTINB` `NEXTREG n,n` `NEXTREG n,A` `PIXELDN` `PIXELAD` `SETAE` `JP (C)` `LDIX` `LDWS` `LDDX` `LDIRX` `LDPIRX` `LDDRX`。
- オペランドの書き方は AILZ80ASM と同じです。
  - `(式)` が命令のアドレスの形として読めるときは、アドレスです（`LD A,(5)` はアドレス 5 から読みます）。括弧の後ろに続きがあれば値です（`LD A,(5)+1` は `LD A,6`）。
  - 括弧の対応は、文字 `'(' ')'` の中の括弧も数えます。`LD A,('A')` はアドレス、`LD A,('(')` は値になります。
  - `(IX+d)` `(IY-d)` の d は −128〜127 です。`(IX)` は `(IX+0)` です。
  - `JR` `DJNZ` の行き先は、次の命令から −128〜127 バイトです。
  - `SUB A,r` は `SUB r` と同じです。`IN F,(C)` と `IN (C)` は同じです。`OUT (C),0` も書けます。

## 疑似命令

| 書き方 | 意味 |
|---|---|
| `DB 式, "文字列", ...`（`DEFB`） | 1 バイトずつ。値は −256〜255 |
| `DW 式, ...`（`DEFW`） | 2 バイトずつ（下位が先） |
| `DS n[, 値]`（`DEFS`） | n バイト。値を書かなければ FFH |
| `ALIGN n` | アドレスが n の倍数になるまで FFH で埋める |
| `名前 EQU 式` | 名前に値を付ける。式はその行で値が決まるものだけ |
| `include "ファイル",B` | ファイルの中身をそのまま置く。今のフォルダ（編集しているファイルのフォルダ）から読む |

- `include ...,B` で置くデータが、プログラムの置き場（FD00H の手前まで）を越えると `Code does not fit` になります。大きなデータは、`//#PAGE` でユーザーのページに入れてください（[user-guide.md](user-guide.md)）。

## 式

- 数: `123`、`0FFH`、`$FF`、`0xFF`、`%1010`、`1010B`、`'A'`。`$` だけなら、その命令のアドレスです。`H` の形の 16 進は、数字で始めます（`C000H` ではなく `0C000H`）。
- 演算子（強い順）: 単項の `-` `+` `~` `!`（`!` も 1 の補数）`LOW` `HIGH` → `*` `/` `%` → `+` `-` → `<<` `>>` → `&` → `^` → `|`。
- `/` と `%` は符号付きです（`-7/2` は FFFDH、`-7%2` は FFFFH）。値は 16 ビットで切ります。
- 比較や、`AND` `OR` `MOD` などの語はありません。

## 名前

| 書き方 | 指すもの |
|---|---|
| `#ASM` のラベル | どの `#ASM` のものでもよい（前でも後ろでも） |
| 関数の名前 | SLANG の関数（前でも後ろでも） |
| `_V_名前` | グローバル変数（その行より前で宣言したもの） |
| `_V_関数_名前` | 関数の静的変数（その行より前で宣言したもの） |
| `_LBL_名前` | 関数の中のラベル（その行より前にあるもの） |
| `_HL` `_BC` `_DE` `_IX` `_IY` `_AF` `_A` `_CARRY` `_ZERO` `_SP` | SLANG の `^HL` などの場所 |
| ランタイムの名前（`PRT`、`P10` など） | ランタイムライブラリの入口。使うと、そのルーチンがプログラムに入る |
| `EQU` で付けた名前、`CONST` | 値 |

- 関数のローカル変数と引数は IY のフレームにあるので、名前では使えません（`#ASM: not a name #ASM can use`）。

### 後ろにある名前

- 式の中の名前が全部その行で値の決まるもの（前のラベル、`EQU`、`CONST`、宣言済みの変数、定義済みの関数）なら、式をその場で計算します（`DW E-S` は、E も S も前にあれば書けます）。
- 値のまだ決まらない名前（後ろのラベル、まだ定義していない関数、ランタイムの名前、`_HL` など）を含む式は、**「名前 1 つ ± 定数」の形だけ**書けます。後ろのラベルどうしの差、`LOW 後ろのラベル`、`後ろのラベル * 2` などはエラーです。ラベルの順を入れ替えれば書けます。
  - `LOW` `HIGH` と `EQU` には、その行で値の決まる名前だけ書けます。
  - ランタイムの名前と `_HL` などは、2 バイトの値（`DW`、`LD HL,nn`、`CALL nn` など）にだけ書けます。
- 「名前 ± 定数」の形の後ろの名前は、1 回のコンパイルで 800 か所までです（越えると `Too many forward references in #ASM`）。
- 最後まで定義されなかった名前は、`Label used but not defined` になります。

## SLANG から `#ASM` のラベルを使う

```
CONST TILEADR = TILES;          // 別名。TILES のアドレス
CONST T2 = TILES + 32;          // 別名に定数を足したもの
VAR BYTE BCOUNTER:BYTECOUNTER;  // ラベルの場所にある変数
ARRAY BYTE MAP[]:TILE_MAP;      // ラベルの場所にある配列（添字 1 つ）
MACHINE SETUP(1):SETUP_ASM;     // ラベルの場所にある機械語（引数は HL、DE、BC）
PRINT(MEM[TILEADR], MEM[BYTECOUNTER]);   // 式の中でラベルを使うと、そのアドレス
```

- `CODE(...)` と初期値の並び（`{ ... }`）の中の `<ラベル>` は、ラベルのアドレス（2 バイト）です。
- グローバルの `CONST` の右辺は、ラベル（か別名）そのものか、その後ろに `+` か `-` と、数か名前を 1 つ書いた形だけです（`TBL`、`TBL + 4`、`TBL - K`）。ほかの形（`TBL + 2 * 2`、`4 + TBL`）は `A #ASM label may only have a constant added` になります。
- ラベルと別名の値はコードの中で決まるアドレスなので、定数の要る場所（配列の大きさ、`ORG`、`WORK`、`#IF`、関数の中の `CONST`）では使えません。
- `:` の後ろに書けるのは、ラベルか別名の名前 1 つだけです（`VAR X:LABEL+1` は書けません。`CONST` で別名を作って書きます）。ラベルの場所に置けるのは、グローバルの変数と配列だけです（関数の中の VAR は `Only a global may be at a #ASM label`）。添字が 2 つの配列は置けません。
- ラベルはマップ（EXTEND M）に出ます（ローカルラベルは出ません）。一覧で ENTER を押すと、その行へ移ります。

## 書けないもの

- `Not supported in #ASM`: `ORG` `MACRO` `ENDM` `REPT` `ENDR` `IF` `ENDIF` `ELSE` `DEFL`、`include "ファイル"`（`,B` の無いもの）、`#` の指令。
- `IXH` `IXL` `IYH` `IYL`（IX・IY の半分）を使う命令。

## エラー

| メッセージ | 意味 |
|---|---|
| `#ASM: syntax error` | 行の形が読めない |
| `#ASM: no such instruction or operands` | 命令の名前か、オペランドの組み合わせが無い |
| `#ASM: the expression needs names defined before it` | 後ろの名前を「名前 ± 定数」以外の形で使った |
| `#ASM: define it before this line` | その行で値が決まっていなければならない名前（`EQU`、`LOW` / `HIGH`、`_V_`、`_LBL_`、`DS` の大きさなど） |
| `#ASM: value out of range` | 1 バイトに入らない値、`JR` の範囲外、`(IX+d)` の範囲外 |
| `#ASM: not a name #ASM can use` | ローカル変数など、アドレスの無い名前 |
| `#ASM: the file cannot be included` | `include` のファイルが無い・読めない |
| `Not supported in #ASM` | 上の「書けないもの」 |
| `Too many forward references in #ASM` | 後ろの名前の参照が 800 か所を越えた |
| `#END missing` | `#END` が無いままソースが終わった |

エラーの行は、その命令の行です。エラーの出た行は捨てて、次の行から続けます。

## PC 版（slangc）との違い

slangc は `#ASM` の中身をそのまま AILZ80ASM に渡します。SLANG IDE は自分のアセンブラでアセンブルするので、次の所が違います。

| 書き方 | SLANG IDE | slangc（AILZ80ASM） |
|---|---|---|
| マクロ・繰り返し・条件・`ORG`・ソースの `include` | エラー | 使える |
| `IXH` `IXL` `IYH` `IYL` | エラー | 使える |
| 後ろのラベルを使う式 | 「名前 1 つ ± 定数」だけ | 何でも |
| `ADD IX,IX` / `ADD IY,IY` | アセンブルできる | エラーになる |
| SLANG の式の中で `#ASM` のラベルを直接使う（`MEM[TBL]`） | そのアドレス | エラー。`CONST` を通せば書ける |
| `CONST X = ラベル` の右辺が「ラベル ± 数か名前 1 つ」以外 | エラー | 通る |
| 初期値の並びの中の `<ラベル>` | ラベルのアドレス | エラー |
| `_V_` の変数と `_LBL_` のラベル | その行より前のものだけ | 後ろのものも使える |

両方で同じに動かすなら、`#ASM` のラベルは `CONST` の別名を通して使い、`_V_` と `_LBL_` は前で宣言したものだけを使ってください。
