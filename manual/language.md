# SLANG の言語（SLANG IDE）

SLANG IDE のコンパイラが受け付ける、SLANG の書き方です。SLANG は、大貫信昭氏が Oh!X（1988 年 3 月号。1990 年 1 月号・1993 年 9 月号に再掲載）で発表した、S-OS 用のコンパイラ言語です。C に似た形で、Algol 系の文法に BASIC の雰囲気があります。1 パスで機械語を出します。

このページは、ZX Spectrum Next の上で SLANG IDE がコンパイルするときの言語を書いています。PC で動くクロスコンパイラ（slangc）との違いは、最後の「PC 版（slangc）との違い」にまとめました。「原典」は、Oh!X で発表された S-OS 版の SLANG のことです。

関連するページ:
- FLOAT（小数）: [float.md](float.md)
- `#ASM`（インラインアセンブラ）: [asm.md](asm.md)
- 関数のライブラリ（表示、入力、Next の機能）: [library.md](library.md)

## プログラムの形

```
// HELLO.SL
VAR I;

MAIN()
BEGIN
  PRINT("HELLO, WORLD!", /);
  FOR I = 1 TO 3
  BEGIN
    PRINT(I, " X ", I, " = ", I * I, /);
  END;
END;
```

- プログラムには、必ず `MAIN()` が要ります。プログラムを走らせると、`MAIN()` が呼ばれます。定義はどこに置いてもかまいません。
- `MAIN()` から戻るか、`STOP()` を呼ぶと、プログラムは終わります。IDE の中で走らせたときは IDE に戻り、EXTEND W で書いた NEX は NextZXOS に戻ります。
- 宣言（VAR、ARRAY、CONST、MACHINE）と関数は、好きな順に並べられます。ただし名前は、宣言より後ろでしか使えません（関数とラベルは、前からも呼べます）。

## 書き方の決まり

### 形は自由

- 行の区切りに意味はありません（C と同じです）。ただし、次は例外です。
  - `//` のコメントは、行の終わりまでです。
  - `"文字列"` は、2 行にまたがれません。
  - 配列の名前と `[` の間、関数の名前と `(` の間に、空白を入れられません。
- 1 行は 255 文字まで、名前は 32 文字までです。
- 名前と予約語の大文字と小文字は、区別しません。

### コメント

```
// コメント        行の終わりまで
/* コメント */     入れ子にできない
(* コメント *)     入れ子にできない
```

### 文の括弧

次の 3 つは、どれも同じ意味の括弧として使えます。

```
{ ... }
[ ... ]
BEGIN ... END;
```

- 関数の本体も、文のまとまりも同じです。
- 原典は `( )` と `｢ ｣` も括弧に数えますが、SLANG IDE では使えません（`( )` は式の括弧だけです。Next の文字に `｢ ｣` はありません）。

## 前処理（# で始まる指令）

指令は行の頭（前に空白があってもかまいません）に書き、その行の終わりまでが指令になります。

```
#INCLUDE ファイル名    別のソースを、その場所に読み込む
#CHAIN ファイル名      続きのソースへ移る（戻らない）
#IF 式                 条件つきでコンパイルする
#ELSE
#ENDIF                 （#END でもよい）
#ASM ... #END          インラインアセンブラ（asm.md）
#MODULE $アドレス PAGE n ... #END   モジュール（下の「モジュール」）
```

- ファイル名は `#INCLUDE LIB.SL` でも `#INCLUDE "LIB.SL"` でもかまいません。今のフォルダ（編集しているファイルのフォルダ）から読みます。
- `#INCLUDE` は入れ子にできます（8 段まで）。1 回のコンパイルで、`#INCLUDE` と `#CHAIN` は合わせて 16 行まで、ファイルは合わせて約 31KB までです。
- 読み込んだファイルの中のエラーは、`ファイル名 Line n:` の形で出ます。
- `#IF` の式が見るのは、それより前にあるグローバルの `CONST` のうち、値がその場で決まるものだけです。知らない名前は 0 です。ただし、宣言の終わり（`;`）より前に `#IF` が来た `CONST` と、後ろの `CONST` に頼っていて値がまだ決まらない `CONST` を使うと、エラーになります（`CONST not known at this #IF`）。`#IF` の中だけ、`ENV_TYPE`（6）と `OS_TYPE`（5）が使えます。`#IF` の行は、1 回のコンパイルで 512 行までです。
- `#ENDIF` と `#END` は、開いている `#IF` があればそれを閉じ、無ければ `#MODULE` を閉じます。
- 行の頭の `//#PAGE ページ ファイル名` は、コンパイラにとってはただのコメントです。IDE が、走らせる前にそのファイルをページに読み込みます（[user-guide.md](user-guide.md)）。

## アドレスの宣言

```
ORG 定数式      機械語の始まりのアドレス（既定 8000H）
WORK 定数式     変数と配列を置く場所の始まり（既定 D000H）
OFFSET 定数式   読むだけ。何もしない
```

- `ORG` と `WORK` は、コードや変数より前に書きます（後ろに書くと `ORG or WORK after code`）。
- どちらも 8000H〜FCFFH の中にします（外なら `ORG or WORK outside 8000H-FCFFH`）。

## メモリの使い方

プログラムが使えるのは **8000H〜FCFFH** です。FD00H〜FFFFH は IDE が使います（書き出した NEX でも同じプログラムが動くように、NEX でも同じ範囲に収めます）。

| 置くもの | 既定の場所 |
|---|---|
| コード（`ORG` から。続けてランタイム） | 8000H〜 |
| WORK（グローバル変数、配列、ランタイムの作業場、最後に関数のフレームの場所（IY の領域、256 バイト）） | D000H〜 |
| スタック | E000H から下へ。下の 1KB を見張る |

- この 3 つが重なったり、8000H〜FCFFH を出たりすると、コンパイルが `Areas overlap or leave 8000H-FCFFH` で止まります。大きな配列を持つプログラムは、`WORK` を動かしてください（たとえば `WORK $A000;`）。
- WORK は、走り始めに 0 で消えます。初期値のある変数と配列は、WORK ではなくコードの中に置かれます（下の「変数」）。
- MMU のうち、付け替えてよいのは MMU2（4000H〜5FFFH）と MMU4〜6（8000H〜DFFFH）です。**MMU7（E000H〜FFFFH）は付け替えないでください**。ポート 7FFD と 1FFD にも書かないでください（MMU6・7 が変わります）。
- 8000H〜FCFFH の外に置くデータは、ユーザーのページ（8K のページ 30〜55）に置きます（[library.md](library.md) の `ZXN_SET_BANK_8K`、[user-guide.md](user-guide.md)）。

### モジュール（`#MODULE $アドレス PAGE n`）

32K を越えるプログラムは、関数の一部を**モジュール**にして、8K のユーザーのページに置けます。プログラムは `ZXN_MODULE(n)` でモジュール n のページを窓（8K のアドレスの範囲）に付けてから、その関数を呼びます。同じ窓に、いくつものモジュールを入れ替えて付けられます。

```
CONST __STACKTOP = $C000;      /* スタックと WORK を、C000H〜DFFFH の窓の外へ */
WORK $A000;
MAIN()
BEGIN
  ZXN_MODULE(0);               /* モジュール 0（ページ 40）を C000H の窓に */
  PRINT(TENX(3), /);
  ZXN_MODULE(1);               /* モジュール 1（ページ 41）に替える */
  PRINT(HUNDX(3), /);
END;

#MODULE $C000 PAGE 40
VAR CNT;                       /* モジュールの変数: ページの中にあり、入れ替えても残る */
TENX(X) BEGIN CNT++; RETURN X * 10 + 1; END;
#END
#MODULE $C000 PAGE 41
HUNDX(X) BEGIN RETURN X * 100 + 2; END;
#END
```

- 見本は `MODULE.SL` です（[samples.md](samples.md)）。
- **書き方**: `#MODULE $アドレス PAGE ページ` を 1 行に書きます（後ろに `RESIDENT` を書いてもかまいません。IDE では何もしません）。モジュールの番号は、`#MODULE` の順に 0、1、2… です。`#END`（または `#ENDIF`）で閉じます。アドレスとページは定数式で書けます。
- **ページ**: ユーザーのページ 30〜55 です（`CONST __RAM2MB = 1;` なら 30〜185）。モジュールどうしで同じページ、`//#PAGE` のデータと同じページはエラーです。1 つのモジュール（モジュールの変数とコード）は 8K に収めます。
- **窓**: アドレスの上 3 ビットで決まる 8K です。使えるのは **8000H〜DFFFH**（MMU4〜6）と、`CONST __LOWRAM = n;` のときの **0000H〜3FFFH**（MMU0・1）です。
  - 窓は、本体のコード・WORK・スタックと重なってはいけません。**既定の WORK（D000H）とスタック（E000H から下）は、C000H〜DFFFH の窓と重なります**。その窓を使うなら、上の例のように `WORK` と `CONST __STACKTOP` で外へ動かしてください。
  - 0000H〜1FFFH のモジュールは 0010H から始め、ページは `__LOWRAM` の n（始まりで付いているページ）にします。2000H〜3FFFH のモジュールは n 以外のページにします。ほかの窓では、n と n+1 は使えません。
  - 4000H〜5FFFH（ULA の画面と NextZXOS の変数）、6000H〜7FFFH、E000H〜FFFFH は使えません。
- **モジュールの変数**: モジュールの中の `VAR` と `ARRAY` は、そのモジュールだけのものです（本体の同じ名前を隠し、`#END` の後は見えません）。窓の頭に置かれ、コードはその後ろに続きます。**モジュールの最初の関数より前に書いてください**。初期値（`= ...`）とアドレス（`:アドレス`）は書けません。走り始めは 0 です（IDE は R・C・W のたびにページを作り直します）。
- 関数、`MACHINE`、`CONST` は全体のものです（本体からも、ほかのモジュールからも呼べます）。ただし `MAIN()` と、ランタイムが呼ぶ関数（`ZXN_SETIM2` の `VSYNC_PROC()`）は本体に書きます。モジュールの中の関数の静的な配列は、本体の WORK に置かれます。
- **`ZXN_MODULE(n)`**: モジュール n のページを、そのアドレスの窓に付けます（NEXTREG 1 回）。**本体からだけ呼んでください**。モジュールの関数から（本体の関数を通っても）届くと、エラーになります（自分の窓を付け替えると、戻る先が消えるためです）。番号の範囲は調べません。呼ぶ前に自動で付けることもしません。
- **窓が同じモジュールどうしの呼び出しはエラーです**（本体の関数を通って届くものも）。窓が違うモジュールどうしは呼べます（両方を付けておきます）。
  - 呼び出しは、関数の呼び出しと、`#ASM` の `CALL 名前`・`CALL cc,名前`・`JP 名前`・`JP cc,名前` の行（名前は関数、`#ASM` のラベル、その別名の CONST）からたどります。
  - `#ASM` ブロックは、それを書いた関数（関数の外なら、そのブロック）とひとまとまりに見ます（ブロックのどのラベルに届いても、ブロックの中の呼び出しに届きます）。
  - 関数のアドレス（`&F`）、`CALL(アドレス)`、`#ASM` の間接の飛び先は調べないので、窓が同じモジュールへは使わないでください。
- モジュールの直下には、`#ASM` ブロック、`ORG`、`WORK` を書けません（関数の中の `#ASM` は書けます。`INCLUDE "ファイル",B` もモジュールのページに入ります）。`#MODULE` の入れ子もエラーです。モジュールは 32 個までです。
- ランタイムは、いつも本体に置きます。
- 走らせた後も、モジュールのページは残ります（IDE は次の R・C・W で作り直します）。EXTEND W の NEX には、モジュールのページを含む 16K のバンクが入ります。
- PC の slangc（slangbuild `--emit nex`）でも、同じソースをビルドできます（下の「PC 版との違い」）。

### コンパイラへの指定の CONST

次の名前でグローバルの `CONST` を書くと、コンパイラへの指定になります。

| 書き方 | 意味 | 既定 | PC 版（slangc） |
|---|---|---|---|
| `CONST __IYSIZE = n;` | 関数のフレームの場所（IY の領域）の大きさ（バイト） | 256 | ただの定数として無視される |
| `CONST __STACKTOP = n;` | スタックの始まり（SP の初めの値） | E000H | 同じ |
| `CONST __RAM2MB = 1;` | 2MB の Next でだけ動くプログラム。ユーザーのページが 30〜185 になる | 0（30〜55） | ただの定数として無視される |
| `CONST __NOROM = 1;` | `PRINT` とキーの入力を、ROM を使わない版にする（[library.md](library.md)） | 0 | 同じ |
| `CONST __LOWRAM = n;` | 0000H〜3FFFH をユーザーのページ n・n+1 にする（`__NOROM = 1` と一緒に。n は 30〜54、`__RAM2MB` で 30〜184。[library.md](library.md)） | 0 | 同じ（slangc は単独の NEX だけ。n は 18〜222） |

- ふつうの `CONST` として書きます。
- MMU6（C000H〜DFFFH）を窓に使うなら、`__STACKTOP` でスタックを C000H より下へ動かしてください。

## 型

| 書き方 | 大きさ | 意味 |
|---|---|---|
| `BYTE` | 1 バイト | 符号なしの 8 ビット整数 |
| `WORD` | 2 バイト | 符号なしの 16 ビット整数（**書かなければこれ**） |
| `FLOAT`、`%%` | 3 バイト | 24 ビットの浮動小数点（[float.md](float.md)） |

- 型は名前ごとに書きます。カンマを越えません（`VAR BYTE A, B` の B は WORD です）。
- `!` は `BYTE` と同じです（`VAR !V1, !V2;`、`ARRAY !B[3];`、引数の `!P`）。原典の `%`（WORD）の書き方は、型としては使えません（`WORD` と書きます。CODE の並びの中の `%,` は使えます）。
- 整数の式は、すべて 16 ビットで計算します。`BYTE` の変数を読むと、0〜255 の値になります。
- ローカル変数と引数の `BYTE` は、2 バイトで置きます。1 バイトになるのは、グローバルの `BYTE` 変数と、配列の要素だけです。

## 定数

| 書き方 | 例 | 意味 |
|---|---|---|
| 10 進 | `1234`、`-5` | |
| 16 進 | `$ABCD`、`12ABH`、`0FFFFH` | `$` を前に、または `H` を後ろに。`H` の形は数字で始める |
| 2 進 | `111011001010B` | `B` を後ろに |
| 文字 | `'A'`、`'\N'` | その文字の番号 |
| 文字列 | `"MESSAGE\N"` | 終わりに 0 が付く。値は文字列のアドレス |
| 記号 | `PC` | `CONST` で付けた名前 |
| `$` | | 今、機械語を置いているアドレス（`CONST`、`ORG`、`WORK` の式では使えない） |
| 小数 | `1.5` | FLOAT の定数（[float.md](float.md)） |

組み込みの記号: `FALSE` = 0、`TRUE` = 1。

### 文字と文字列の中の `\`

| 書き方 | 値 |
|---|---|
| `\N` `\n` `\/` | 0DH（改行） |
| `\0` | 00H |
| `\C` `\c` | 0CH |
| `\R` `\r` | 1CH |
| `\L` `\l` | 1DH |
| `\U` `\u` | 1EH |
| `\D` `\d` | 1FH |
| `\x41` | 16 進 2 桁までの値（この例は 41H） |
| `\\` `\"` `\'`、ほかの文字 | その文字そのもの |

## 変数（VAR）

### ふつうの変数

```
VAR HENSUU, ABC;
VAR BYTE FLAG, WORD COUNT;
```

### 間接変数（変数としても配列としても使える）

```
VAR BYTE POINT[], KANSETU[];
```

- 間接変数そのものは、2 バイトのアドレスです。`POINT[i]` は、そのアドレスから数えて i 番目の要素です。
- `VAR F[][15];` は 2 次元の間接変数です（1 行 16 要素として数えます）。
- `VAR FLOAT FP[];` は、要素が 3 バイトです（[float.md](float.md)）。

### アドレスを決める

```
VAR XY:$C000, BYTE Z[]:$D000;
```

- アドレスを決めた変数には、初期値を書けません（`No initial value with a ':' address`）。
- `#ASM` のラベルの場所にも置けます（[asm.md](asm.md)）。

### 初期値（グローバルと静的な宣言だけ）

```
VAR A = 0, B = 3, C[] = $C000;
```

- 初期値はコンパイルのときに決まり、走らせるたびに入れ直すことはしません。
- 初期値のある変数は、`WORK` ではなくコードの中に置かれます（WORK は走り始めに 0 で消えるためです）。

## 配列（ARRAY）

```
ARRAY BYTE ABUF[5], WORD C[3], FLOAT FA[3];
ARRAY BYTE ABC[5][3];          2 次元
ARRAY ABC[10]:$C000;           アドレスを決める
ARRAY ABC[]:$C000;             アドレスを決めるときは大きさを省ける
ARRAY BYTE DT[4] = {0, 1, 2, 3, 4};
```

- **大きさの数 + 1 個**の要素ができます（`ARRAY BYTE BUFF[10]` は BUFF[0]〜BUFF[10] の 11 個）。大きさを省くと 0（1 個）です。
- 添字は 2 つまでです。
- 初期値が足りなければ 0 で埋めます。多すぎるとエラーです（`More initial values than elements`）。
- 1 つの配列は 64KB 未満です。WORK に置く変数と配列の合計も 64KB 未満です（越えると `Array too large`）。実際には、8000H〜FCFFH に収まる大きさまでです（上の「メモリの使い方」）。
- 関数の中で大きさを書いた `ARRAY` は、静的な場所に置かれます（関数が自分を呼ばなければ、ローカルと同じように使えます）。

## 名前の付いた定数（CONST）

```
CONST PC = $8001, MZ = 2000;
CONST WIDTH2 = WD * 2;
```

- グローバルにも、関数の中にも書けます。関数の中の `CONST` は、その関数の中だけの名前です（グローバルと同じ名前は `Name already defined`）。
- グローバルの `CONST` は、後ろで定義する `CONST` を使ってもかまいません（`CONST X = Y * 2; CONST Y = 3;`）。自分自身に頼るものはエラーです（`CONST depends on itself or is undefined`）。
- 小数の `CONST`（`CONST PI = 3.14159;`）は [float.md](float.md) にあります。
- `#ASM` のラベルに別の名前を付ける `CONST`（`CONST TBL2 = TBL + 4;`）は [asm.md](asm.md) にあります。
- 書けないもの:
  - `CONST X = {1, 2, 3};`（並びの CONST。`Not supported yet`）。`ARRAY` に初期値を書いてください。
  - `CONST ASM X = 1;`（`'=' expected`）。

## MACHINE 宣言（グローバルだけ）

機械語のルーチンを、SLANG の関数として呼べるようにします。

```
MACHINE MSUB(2):$C000;         アドレス C000H、引数 2 つ
MACHINE MON(0):$1F8E, KEY(1):$1F90;   カンマで続けられる
MACHINE SETUP(1):SETUP_ASM;    #ASM のラベル（asm.md）
```

関数の定義と同じ場所に、`MACHINE` を付けずに書く形もあります。

```
MON:$1F8E(0);                  アドレスと引数の数
TWICE(1) [ CODE($29) ];        本体を CODE で書く（ADD HL,HL）。終わりに RET が付く
```

- 引数の渡し方:

| 引数の数 | 渡し方 |
|---|---|
| 0 | CALL するだけ |
| 1 | HL |
| 2 | HL、DE |
| 3 | HL、DE、BC |
| 4 以上 | スタックに積んで CALL |

- 戻り値は HL です。FLOAT は返せません。
- アドレスも本体も無い宣言（`MACHINE F(1);`）は、まだ使えません（`Not supported yet`）。
- 引数の数を省いた形（原典の `MACHINE PRINTF();`。引数の数を HL に入れて呼ぶ形）はありません。`()` は引数 0 個です。
- プログラムに無い名前を `NAME(...)` で呼ぶと、ランタイムライブラリの同じ名前の関数を、この形で呼びます（[library.md](library.md)）。ライブラリにも無ければ `Undefined name` になります。

## 名前の届く範囲

- **ローカルの名前**: 静的・ローカルの宣言、仮引数、ラベル。その関数の中だけで使えます。
- **グローバルの名前**: 関数の名前、グローバルの宣言。プログラム全体（宣言より後ろ）で使えます。
- 同じ名前なら、ローカルの名前が勝ちます。

| 宣言の場所 | メモリ | できること |
|---|---|---|
| グローバル（関数の外） | 静的 | アドレスの指定、初期値、MACHINE 宣言 |
| 静的（関数の頭と `BEGIN` の間） | 静的 | アドレスの指定、初期値 |
| ローカル（関数の `BEGIN` の後ろ） | 呼ぶたびに作る（IY のフレーム） | 引数と合わせて **240 バイトまで**。アドレスの指定と初期値は不可 |

## 関数

```
SUB(X, Y)
  VAR I;            (* 静的な宣言 *)
  BEGIN
    VAR L;          (* ローカルの宣言 *)
    I = X + Y;
    RETURN(I);
  END;
```

- 値を返すには、`RETURN(式);` と書くか、最後を `END(式);` にします。戻ったときの HL（FLOAT の関数は AHL）が、関数の値です。
- 引数は 8 個まで、ローカル変数と合わせて 240 バイトまでです（越えると `More than 8 parameters`、`More than 240 bytes of locals`）。
- 関数は、定義より前でも呼べます。最後まで定義されなければ `Function used but not defined` になります。

### 引数と戻り値の型

```
SUB(WORD A, FLOAT B, BYTE C, BYTE P[])
F:FLOAT(FLOAT X)
  BEGIN
    RETURN X * X;
  END;
```

- 型を書かない引数は `WORD` です。`BYTE` の引数も 2 バイトで置きます。
- `P[]` の形の引数は、間接変数です（呼ぶ側はアドレスを渡します）。
- 関数の名前の後ろに `:FLOAT` を書くと、FLOAT を返します（[float.md](float.md)）。`:WORD` か、何も書かなければ WORD です。
- 型を書いた関数は、呼ぶときの引数の数を確かめます（違えば `Wrong number of arguments`）。型を 1 つも書かない関数は確かめません。

### 呼び出しの仕組み（機械語と混ぜるとき）

- 関数の引数とローカル変数は、IY が指すフレームに置きます。呼ぶ側は、引数を IY+70H から順に書いてから CALL します（WORD は 2 バイト、FLOAT は 3 バイト）。
- ローカル変数のある関数は、入口で IY を進め、出口で戻します。フレームは、WORK の終わりの IY の領域（既定 256 バイト。`CONST __IYSIZE`）に作ります。
- 関数を深く呼びすぎて IY の領域を越えると、そこでプログラムを止めます（IDE では `Run ended: FRAME`）。再帰の深いプログラムは、`__IYSIZE` を大きくしてください。

## 演算子

| 種類 | 演算子 |
|---|---|
| 算術（符号なし） | `+` `-` `*` `/` `MOD`、単項の `+` `-` |
| 符号付き | `.*.` `./.` `.MOD.` `.<<.` `.>>.` `.<.` `.>.` `.<=.` `.>=.` |
| ビット | `AND` `OR` `XOR` `CPL` `<<` `>>` `HIGH` `LOW` |
| 論理 | `NOT`（真なら 0、偽なら 1）、`&&` `\|\|` |
| 比較（真 = 1、偽 = 0） | `==` `<>` `!=` `>` `>=` `<` `<=` |
| 代入 | `=` `+=` `-=` `*=` `/=` |
| その他 | `++` `--`（前にも後ろにも）、`&`（アドレス）、`? :`、`,` |

強い順:

```
1.  ( ) [ ]
2.  ++ -- &
3.  + - HIGH LOW NOT CPL         （どれも単項）
4.  * / MOD << >> .*. ./. .MOD. .<<. .>>.
5.  + -
6.  < > <= >= .<. .>. .<=. .>=.
7.  == <> !=
8.  AND OR XOR
9.  &&
10. ||
11. ? :
12. = += -= *= /=
13. ,
```

- `AND` `OR` `XOR` は、比較より弱いです（`A == 1 AND B == 2` は、そのまま書けます）。
- `==` `<>` `!=` は、`<` などより弱いです（`2 < 3 == 1` は 1）。
- `&&` は `||` より強いです（`1 || 0 && 0` は `1 || (0 && 0)` で 1。PC 版も同じです）。
- `&&` `||` は、左で結果が決まれば右を計算しません。`AND` `OR` は、両方とも計算します。
- `/` と `MOD` は符号なしです。0 で割った商は 0、余りは割られる数です。
- シフトの回数は、下の 4 ビットだけを見ます（`1 << 16` は 1、`1 << 17` は 2）。
- `C = A++` の C は、足す前の値です。

## 文

### IF

```
IF 式 [THEN] 文1 [ELSE 文2] [ENDIF;]
```

- `ELSE IF` は、`ELSEIF` か `EF` とも書けます。
- `THEN` と `ENDIF` は省けます。

### FOR

```
FOR 変数 = 式1 TO|DOWNTO 式2 [DO] 文 [NEXT;]
```

- **先に文を実行してから、終わりかどうかを調べます**。`FOR I = 5 TO 1` でも、1 回は実行します。
- 終わりの値（式2）は、回るたびに計算し直します。
- 1 ずつしか進みません（`STEP` はありません）。ほかの幅で進めるなら、`WHILE` を使ってください。
- 文は、1 つの文でも、括弧のまとまりでもかまいません。

### WHILE、REPEAT、LOOP

```
WHILE 式 [DO] 文 [WEND;]
REPEAT 文 UNTIL 式;
LOOP 文;                 いつまでもくり返す（EXIT で抜ける）
```

### CASE

```
CASE 式 [OF] {
  定数式1 [:] 文
  定数式1 TO 定数式2 [:] 文          範囲
  定数式1, 定数式2, 定数式3 [:] 文   いくつかの値
  OTHERS [:] 文                       ほかのすべて（最後に書く）
}
```

- 上から順に比べ、合ったものを実行して CASE を抜けます。
- 式は 1 回だけ計算します。
- 枝の中の `EXIT` と `CONTINUE` は、CASE の外側のループのものです（CASE はループに数えません）。ループの中にない CASE で書くと、エラーになります。

### EXIT、CONTINUE

```
EXIT;               いちばん内側のループを抜ける（C の break）
EXIT(式);           式の数だけ、外側のループまで抜ける
EXIT TO ラベル;     ラベルへ飛ぶ（ループの外へ）
CONTINUE;           ループの次の回へ（REPEAT では UNTIL の判定へ）
```

- ループと CASE の入れ子は、合わせて 16 段までです。
- ループの外の `EXIT` と `CONTINUE` は、エラーです（`EXIT or CONTINUE outside a loop`）。

### RETURN、GOTO、ラベル

```
RETURN;
RETURN(式);
GOTO ラベル;
ラベル:
```

- ラベルは、関数の中だけに置けます。`GOTO` は、関数の中のどこへでも飛べます。

## システム配列

| 名前 | 意味 |
|---|---|
| `MEM[式]` | メモリを 1 バイトずつ読み書きする |
| `MEMW[式]` | メモリを 2 バイトずつ読み書きする |
| `PORT[式]` | I/O ポートを 1 バイトずつ（アドレスは 16 ビット。`PORT[$FE]`、`PORT[$FFFD]`） |
| `PORTW[式]` | I/O ポートを 2 バイトずつ |
| `SOS[式]` `SOSW[式]` | `MEM[]` `MEMW[]` と同じ（S-OS の名残） |

## レジスタの変数

| 名前 | 意味 |
|---|---|
| `^A` | A レジスタ |
| `^BC` `^DE` `^HL` | レジスタの組 |
| `^IX` `^IY` | インデックスレジスタ |
| `^AF` | AF |
| `^SP` | スタックポインタ |
| `^CARRY` `^CY` | キャリーフラグ（1 か 0） |
| `^ZERO` | ゼロフラグ（1 か 0） |

- `CALL(アドレス)` の前に値を入れておくと、そのレジスタの値で呼びます。`CALL` と `GETREG()` の後で、レジスタの値が入ります。
- 原典の `@KBUFF` はありません。

## CODE

`CODE(...)` は、機械語をその場に置きます。式の中にも書けます。

| 項目 | 意味 |
|---|---|
| `"文字列"` | 文字の並びをそのまま（終わりの 0 は付けない） |
| `[式]` | 式の値を HL に入れるコード |
| `<ラベル>` | ラベルのアドレス（2 バイト） |
| `型, 定数式` / `定数式` | 型に合わせて 1 か 2 バイト。型を省けば 1 バイト |

```
A = CODE([5], $23);      HL = 5 の後に INC HL。A は 6
```

## PRINT

`PRINT(項目, 項目, ...)` で、画面に出します。

| 項目 | 意味 |
|---|---|
| `"文字列"` | 文字列をそのまま |
| `/` | 改行 |
| `値` | 10 進で左詰め |
| `FORM$(値, n)` | 10 進で n 桁の右詰め |
| `DECI$(値)` | 10 進で 5 桁の右詰め |
| `%(値)` / `PN$(値)` | 符号付きの 10 進で左詰め |
| `HEX2$(値)` | 16 進 2 桁 |
| `HEX4$(値)` | 16 進 4 桁 |
| `MSG$(アドレス)` | そのアドレスから、0DH の手前までの文字 |
| `MSX$(アドレス)` / `!(アドレス)` | そのアドレスから、0 の手前までの文字 |
| `CHR$(n)` | n の上位バイト、下位バイトの順に 1 文字ずつ。0 のバイトは出さない（`CHR$(65)` は A だけ） |
| `CR$(n)` | 改行を n 回 |
| `FL$(x)` | FLOAT の値（[float.md](float.md)） |
| `STR$(c, n)` | 文字 c（文字の番号）を n 個（`STR$('*', 5)` は `*****`） |
| `SPC$(n)` | 空白を n 個 |
| `TAB$(n)` | カーソルを n 桁右へ |

- 画面は **32 桁 × 24 行**です（ULA の画面に ROM の字）。行の終わりで次の行へ移ります。
- **スクロールしません**。24 行目より下へ書き進めると、画面の外のメモリを書いてしまいます。`LOCATE` で場所を決めて書いてください。
- 文字の画面の関数（`LOCATE` など）は [library.md](library.md) にあります。

## 組み込みの関数

名前だけ挙げます。詳しくは [library.md](library.md) にあります。

| 関数 | 意味 |
|---|---|
| `STOP()` | プログラムを終える |
| `LOCATE(X, Y)` | 文字を書く場所を決める（X 0〜31、Y 0〜23） |
| `INKEY(n)` | キー。n = 0 は今押しているキー（無ければ 0）、それ以外は押されるまで待つ |
| `BIT(値, n)` `SET(値, n)` `RESET(値, n)` | n ビット目を調べる / 1 にした値 / 0 にした値 |
| `ABS(n)` | 絶対値（符号付きとみる） |
| `SEX(n)` | 1 バイトの符号を 2 バイトに広げる |
| `SGN(n)` | 正なら 1、0 なら 0、負なら −1 |
| `RND(n)` | 0〜n−1 の乱数（`RND(1)` はいつも 0） |
| `SRAND(n)` | 乱数の種を決める |
| `MIN(a, b)` `MAX(a, b)` | 小さい方 / 大きい方（符号なし） |
| `MEMCPY(先, 元, 長さ)` `MEMSET(アドレス, 値, 長さ)` | メモリをコピーする / 埋める |
| `STRLEN(アドレス)` | 0 で終わる文字列の長さ |
| `VTOS(値, アドレス)` | 数を文字列にする（6 バイトの場所が要る） |
| `GETREG()` | レジスタの値を、レジスタの変数に入れる |
| `CALL(アドレス)` | レジスタの変数の値をレジスタに入れて呼ぶ |

- 原典の `BEEP()` はありません（`Undefined name`）。
- `INPUT()` `GETL()` `GETLIN()` `LINPUT()`（行の入力）、`WIDTH()` `SCREEN()` `PRMODE()` は、書けますが何もしません（Next のランタイムに中身がありません）。

## 上限

| 項目 | 上限 |
|---|---|
| 1 行 | 255 文字 |
| 名前 | 32 文字 |
| 関数の引数とローカル変数 | 240 バイト（引数は 8 個まで） |
| ループと CASE の入れ子 | 16 段 |
| 括弧やブロックの入れ子 | 数百段（尽きる前に `Nested too deeply`） |
| 名前の表 | 約 4KB（32 文字の名前で約 90 個）。いっぱいになると `Symbol table full` で止まる |
| テキスト | 65,535 バイト |
| `#INCLUDE` / `#CHAIN` | 1 回のコンパイルで 16 行、8 段まで。ファイルは合わせて約 31KB |
| `#IF` | 1 回のコンパイルで 512 行 |
| 配列 | 1 つ 64KB 未満。WORK の変数の合計も 64KB 未満 |

## エラー

コンパイルのエラーは `Line n: メッセージ` の形で出ます（読み込んだファイルの中なら、前にファイル名が付きます）。エラーの文の次の `;` まで飛ばして続け、10 件で止めます。エディタは、最初のエラーの行へ移ります。

| メッセージ | 意味 |
|---|---|
| `Syntax error` | 文の形が読めない |
| `Line longer than 255 characters` | 行が長すぎる |
| `Name longer than 32 characters` | 名前が長すぎる |
| `Bad number` | 数の書き方が違う |
| `Unterminated string` | `"` が閉じていない |
| `Undefined name` | 知らない名前（ライブラリにも無い） |
| `Name already defined` | 同じ名前がもうある |
| `Symbol table full` | 名前の表がいっぱい |
| `';' expected` `')' expected` `']' expected` `'=' expected` | その記号が要る |
| `Name expected` `Variable expected` `Expression expected` | 名前・変数・式が要る |
| `Constant expression expected` | 値がコンパイルのときに決まる式が要る |
| `More than 240 bytes of locals` | 引数とローカル変数が 240 バイトを越えた |
| `More than 8 parameters` | 引数が 8 個を越えた |
| `CONST __NOROM must be 0 or 1` | `__NOROM` の値が 0 と 1 のほか（[library.md](library.md)） |
| `CONST __LOWRAM must be 0 or a page from 30 to 54 (184 with __RAM2MB)` | `__LOWRAM` のページが範囲の外 |
| `CONST __LOWRAM needs CONST __NOROM = 1` | `__LOWRAM` に `__NOROM = 1` が無い |
| `Loops nested deeper than 16` | ループと CASE の入れ子が深すぎる |
| `Code does not fit` | コードが置き場に収まらない |
| `ORG or WORK outside 8000H-FCFFH` | `ORG` / `WORK` が範囲の外 |
| `ORG or WORK after code` | `ORG` / `WORK` を、コードや変数の後ろに書いた |
| `Areas overlap or leave 8000H-FCFFH` | コード、WORK、スタックが重なるか、範囲を出る |
| `MAIN() is not defined` | `MAIN()` が無い |
| `Function used but not defined` | 呼んだ関数が定義されていない |
| `CONST depends on itself or is undefined` | `CONST` が自分自身か、決まらない名前に頼っている（`$` もこれになる） |
| `Wrong number of arguments` | 引数の数が違う |
| `TO or DOWNTO expected` `BEGIN expected` `END expected` `UNTIL expected` | その語が要る |
| `The runtime needs a function that is not defined` | ランタイムが、プログラムの側にあるはずの関数を求めている（`ZXN_SETIM2` を使うのに `VSYNC_PROC()` が無い、など） |
| `Not supported yet` | まだ使えない書き方（並びの `CONST X = {...}`、アドレスの無い MACHINE など） |
| `Label used but not defined` | 使ったラベルが無い |
| `Nested too deeply` | 括弧やブロックの入れ子が深すぎる |
| `#INCLUDE file not found, too big or nested too deeply` | `#INCLUDE` / `#CHAIN` のファイルが無い、大きすぎる、深すぎる |
| `More than 16 #INCLUDE or 512 #IF lines` | `#INCLUDE` か `#IF` が多すぎる |
| `EXIT or CONTINUE outside a loop` | ループの外の `EXIT` / `CONTINUE`（ループの中にない CASE の中も） |
| `CONST not known at this #IF` | `#IF` が、まだ値の決まらない `CONST` を使った（宣言の `;` より前の `#IF`、後ろの `CONST` に頼る `CONST`） |
| `OTHERS must be the last branch` | `OTHERS` の後ろに枝がある |
| `More initial values than elements` | 初期値が要素より多い |
| `Array too large` | 配列が大きすぎる |
| `No initial value with a ':' address` | アドレスを決めた変数に初期値を書いた |
| `Runtime library damaged` | ランタイムライブラリが壊れている（IDE を起動し直す） |

`#MODULE` のエラーです（上の「モジュール」）。多くは `#MODULE` の行に出ます。

| メッセージ | 意味 |
|---|---|
| `#MODULE needs PAGE n in the IDE (#MODULE $addr PAGE n)` | `PAGE` が無い |
| `Write #MODULE $addr PAGE n [RESIDENT] on one line` | 行の残りに、ほかの語がある |
| `#MODULE PAGE must be 30 to 55 (185 with __RAM2MB)` | ページがユーザーのページの外 |
| `#MODULE PAGE is already used by another #MODULE` | ページがほかのモジュールと同じ |
| `#MODULE PAGE has //#PAGE data` | ページに `//#PAGE` のデータがある |
| `#MODULE PAGE is not free (CONST __RAM2MB needs a 2MB Next)` | 56〜185 のページが空いていない（1MB の Next など） |
| `#MODULE window must be 0000H-3FFFH or 8000H-DFFFH` | 窓が使えない場所 |
| `#MODULE at 0000H-1FFFH starts at 0010H or later` | 0000H〜000FH から始めた |
| `#MODULE at 0000H-3FFFH needs CONST __LOWRAM` | 0000H〜3FFFH の窓に `__LOWRAM` が無い |
| `#MODULE at 0000H-1FFFH must use the __LOWRAM page` | 0000H〜1FFFH の窓のページが `__LOWRAM` の n でない |
| `#MODULE at 2000H-3FFFH: the __LOWRAM page is for 0000H-1FFFH` | 2000H〜3FFFH の窓に n を使った |
| `#MODULE: the __LOWRAM pages n and n+1 are for 0000H-3FFFH` | ほかの窓に n か n+1 を使った |
| `#MODULE window overlaps the main code, WORK or stack (move them)` | 窓が本体のコード・WORK・スタックと重なる |
| `#MODULE does not fit its 8K window` | モジュールの変数とコードが窓に収まらない |
| `A #MODULE's VAR and ARRAY come before its functions, without = or :` | モジュールの変数が関数の後ろにある、初期値やアドレスが付いている |
| `No #ASM block at the top level of a #MODULE` | モジュールの直下の `#ASM` ブロック |
| `#MODULE inside a #MODULE` / `#MODULE without #END` / `#END without #MODULE` | 入れ子、閉じ忘れ、余分な `#END` |
| `Too many #MODULEs (32)` | モジュールが 33 個以上 |
| `#MODULE reaches a function of another #MODULE in the same window` | 窓が同じモジュールの関数に届く呼び出し |
| `ZXN_MODULE is reached from a #MODULE: call it from the main program only` | モジュールから `ZXN_MODULE` に届く |
| `MAIN() or a function the runtime calls is in a #MODULE` | `MAIN()` や、ランタイムが呼ぶ関数（`VSYNC_PROC()`）をモジュールに書いた（始まりと割り込みは、本体のページのまま呼ぶため） |
| `Too many references from #MODULEs (870)` / `Too many functions in #MODULEs (256)` / `Too many calls to check the #MODULEs` / `Too many names for a #MODULE` | コンパイラの表がいっぱい（モジュールを減らす、まとめる） |

FLOAT のエラーは [float.md](float.md)、`#ASM` のエラーは [asm.md](asm.md) にあります。

## PC 版（slangc）との違い

PC のクロスコンパイラ（slangc、zxn の環境）でも、同じソースが同じに動くことを目指しています。違うところは次のとおりです。

### SLANG IDE にしかないもの

- `CONST __IYSIZE`、`__RAM2MB`（上の「メモリの使い方」）。slangc では、ただの定数として通り、何も起きません。広げたつもりのプログラムが、slangc ではエラーにならずに狭いまま動くので、気をつけてください。（`__STACKTOP`、`__NOROM`、`__LOWRAM`、8000H〜FCFFH の置き場の検査は、slangc でも同じです。`__LOWRAM` は、slangc では単独の NEX のときだけで、ページは 18〜222 です。）
- `//#PAGE`（slangc にとっては、ただのコメントです。PC では、nexcreator の設定に `!MMU./ファイル名,ページ,$0000` と書きます）。
- `#CHAIN`（slangc ではエラーです）。
- モジュールから使う本体の名前のうち、次のものは slangbuild（`--emit nex`）ではリンクできません（アセンブルのエラー `未定義:…` になります）。IDE では使えます。
  - 本体の関数の中の `#ASM` のラベル。
  - `#ASM` の行の頭に `名前:` か `名前 EQU` と書いていない名前。
  - 本体の `#ASM` で 10 進で書いた `EQU`（`PAD EQU 16`。16 進の `$10` なら通ります）。
  - 本体の `EQU` でモジュールのコードの大きさが変わるもの（`DS PAD+1` など）は、slangbuild がエラーで止めます。
- `FOR ... DO` の後ろに、括弧でない文 1 つ（slangc はブロックを求めます）。
- 関数の中で `VAR` を付けずに `!` で始める宣言（`!X;`。`BYTE X;` と同じ）。slangc はエラーにします（`VAR !X;` なら両方で通ります）。

### SLANG IDE で書けないもの

- `CONST X = {並び}`、`CONST ASM`、アドレスも本体も無い `MACHINE`。
- `PAGE` の無い `#MODULE`（slangc では、ページを決めない別の bin になります）、ページ 18〜29・56 以上（`__RAM2MB` なら 186 以上）。
- アドレスを決めた変数の初期値（`VAR X:$D080 = 7;`。slangc は起動のときに代入します）。

### 作りは違うが、結果は同じもの

- ローカル変数の置き場、初期値のある変数の置き場（SLANG IDE はコードの中）、文字列の置き場、関数の入口のフレームの見張り（slangc にはありません）。アドレスや大きさが違うだけです。
- 大きさのあるローカルの `ARRAY` は、静的な場所に置きます（関数が自分を呼ばなければ同じです）。
- CASE の式は 1 回だけ計算します（slangc は比べるたびに計算します）。副作用の無い式なら同じです。
- IF / WHILE の条件の `AND` `OR` は、両方を計算します（slangc は、左で決まれば右を飛ばします）。右に副作用が無ければ同じです。
- `a[i] = v` は、アドレスを先に計算します（slangc は値を先に）。副作用が無ければ同じです。
- `#MODULE`: ランタイムは、いつも本体に置きます（slangc は、`RESIDENT` が無ければモジュールの中に複製します）。モジュールの変数は窓の頭に置き、コードはその後ろです（slangc はコードの後ろ）。そのため IDE では、モジュールの `VAR` と `ARRAY` を最初の関数より前に書きます（そう書いたソースは、slangc でも同じに動きます）。モジュールの関数の静的な配列は、本体の WORK に置きます。
- `#IF` の偽の枝の中の `#MODULE ... #END`: IDE はモジュールごと飛ばします。slangc は、モジュールの `#END` が `#IF` を閉じてしまい、後ろでエラーになります。

### 古い slangc とは結果が違うもの

slangc の古い版では、次の書き方の結果が違っていました。今の slangc では、SLANG IDE と同じ結果になります。古い slangc を使うときは気をつけてください。

- `EXIT(n)`（古い slangc は 1 段だけ抜けました）、REPEAT の中の `CONTINUE`（判定せずに頭へ戻りました）、`EXIT TO ラベル`
- `C = A++`（古い slangc は足した後の値）、`c ? a : b`（スタックが崩れました）
- `VAR p[] = アドレス`（0 のままでした）、`NAME:アドレス(n);`、`CODE([式], ...)`
- `#IF` の中の、右辺が式の CONST（古い slangc は 0 として見ました）
- `CHR$(65)`（古い slangc は 0 のバイトも字として出し、2 文字になりました）
- `STR$` `SPC$` `TAB$`（古いランタイムでは終わりませんでした）

FLOAT の違いは [float.md](float.md)、`#ASM` の違いは [asm.md](asm.md) にあります。
