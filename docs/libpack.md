# libpack（ランタイム断片のパック）の結果

`tools/libpack.py` が、SLANG-compiler の zxn のランタイム断片を `SLANGZXN.SLB` にまとめる。形式は `docs/slb-format.md`。

```sh
AILZ80ASM=/path/to/AILZ80ASM SLANG_HOME=/path/to/SLANG-compiler python3 tools/libpack.py --output build/SLANGZXN.SLB \
    --report build/libpack.txt --cache build/cache
```

- 入力: `runtime/` の core.asm、libfloat.asm、libzxn_base/print/input/file/nextdaw/norom.asm（zxn.env の順。norom は e99183d から）と、`lib/zxn_ide.asm`（差し替え）。
- 1 回に約 90 秒かかる（AILZ80ASM を約 520 回呼ぶ）。`--cache` を付けると、入力が同じなら結果を使い回す。

## 結果（2026-11-07）

| 項目 | 値 |
|---|---|
| 断片 | 202（差し替えの元 `FOPEN__ORIG` など 6 つを含む）。NEX の書き出しを足してから 205（単独の NEX 用の `SLANGINIT__NEX`、`STOP__NEX`、`__IYCHK__NEX`） |
| 塊（PC 側で組んで確かめる単位） | 170 |
| ピース（リンクの単位） | 204（断片 202 + `@init_code` 2） |
| コードの合計 | 5,524 バイト |
| SLB の大きさ | 19,992 バイト（ページ 3 枚） |
| 拒否 | 0 |
| フォールスルー | 18 + 空の入口 2（NOTHL、SLSHIFTHLDE）。11 月 8 日から 17（FLOGY を `lib/zxn_ide.asm` で差し替え、FLOG へ落ちなくなった）。いまは本体の FLOGY（slang #270 で直った）で、17 のまま |
| 断片をまたぐ JR/DJNZ | 18。PCHR を差し替えていた間は 17（PCHR を `lib/zxn_ide.asm` で差し替え、`JR PRT` が `JP PRT` になった）。いまは 18（本体の PCHR（slang #272）の `JR NZ,PRT`） |
| ランタイムの元 | `$SLANG_HOME/runtime`（`--runtime`・`$SLANG_RUNTIME` で別の所も指せる）。SLANG-compiler の main を `git archive` で取り出したもので、試験の slangc と同じ木。今は 7a5c4a2。これまでの順: 612d67c、2014db3、df24e85、e99183d、26d87d3、b9ecaea、de605f8、ea11082、7a5c4a2。その前は SLANG-compiler の作業ツリー（slang の作業中の枝のこともある） |
| 差し替えの元（`__ORIG`） | ファイルの 6 つ（`FOPEN__ORIG` など）。しばらくの間、`FOPEN`・`FREAD`・`FWRITE`・`FSEEK` は `lib/zxn_ide.asm` の `EXX` の無い `FOPEN__NEX` などを呼んでいた（slang #273 で直ったので戻した） |

### slangc との大きさの比べ（L5）

net8 の slangc で組んだプログラムのランタイム部分（`RUNTIME_INIT` から `SLANG_PROG_END` まで）と、同じ断片を `libpack.link` でつないだ大きさを比べた。

| プログラム | slangc | libpack | 差 |
|---|---|---|---|
| HELLO（`PRINT("HELLO",/)`） | 147 | 147 | 0% |
| game_nomusic | 2,044 | 2,164 | +5.9% |

game_nomusic の増分は、IDE 用のファイル関数の包み（`FOPEN__ORIG`、`FCLOSE__ORIG`、`FREAD__ORIG`、`__RTEXIT`）だけである（比べたときのもの。のちに一時、`FOPEN__ORIG`、`FREAD__ORIG` を `FOPEN__NEX`、`FREAD__NEX` にしていた）。

## 決め方（初めの設計から変えたところ）

1. **リンクの単位を塊からピースに変えた。**
   - 最初は塊（フォールスルーと JR でつながった断片の集まり）ごとにリンクしていた。すると、使わない断片まで入り、slangc より HELLO で 34%、game_nomusic で 25% 大きくなった。
   - 塊は「PC 側で組んで、再配置を 2 通りに数えて確かめる単位」として残した。リンクは断片ごとに行う。
   - ピースをまたぐ JR は、リンク時に変位を計算し直す。番号順に並べるので、間が抜けても距離は縮むだけで届く。
2. **`#if exists X` は、`#else` の側が X を自分で定義していれば、`#else` の側を使う。**
   - libfloat の f24add と f24mul は、どちらも `#else` の中に return_CDE を持っている。
   - 初めの設計では「X があるとみなす」としていた。そうすると f24add の分（225 バイト）が、f24mul だけを使うプログラムにも入る。
   - `#else` を使えば、どちらも自分だけで完結する。2 つ目の return_CDE は `return_CDE__f24mul` に名前を変える。動きは同じ。
   - `#else` が X を定義しない形なら、初めの設計どおり「X がある」とみなし、X を持つピースに依存させる。
3. **EQU や `@works` だけを持つ空の断片（ZXNCALLS、ZXNDAWCALLS、ZXNWORK）は、次へフォールスルーしないとみなす。**
   - 中身が何もない空の断片（NOTHL、SLSHIFTHLDE）は、別名の入口として次の断片へ流れる。
4. **フォールスルーと `@calls` の食い違いは、止めずに警告にした。**
   - 初めの設計では「食い違えば止める」としていた。
   - 食い違っても、こちらは次のピースを必ず依存に入れるので、安全な側に倒れている。
5. **ライブラリに無い名前の `@calls` は、止めずに警告にした。**
   - クロスコンパイラも黙って無視している（`RuntimeManager.MarkUsed`）。
7. **ROM を使わない版 `X__NOROM`（slang #279、zxn.env の norom）と、0000H〜3FFFH を RAM にする版 `X__LOWRAM`（#280、lowram）は、組の表にして実機のリンカに渡す。**
   - slangc は、ソースに `CONST __NOROM = 1;` があると、X の中身（コードと `@calls`・`@works` などの属性）を X__NOROM のものに替え、名前と出力の順は X のままにする。X へフォールスルーする断片（PHEX → PRT）や X へ飛ぶ JR（PCHR・CRDISP の `JR PRT`）は、新しい中身に届く。
   - libpack は、X と X__NOROM の両方をピースにし、組（X、X__NOROM のピース番号）を SLB に書く（`docs/slb-format.md`）。実機のリンカは、`CONST __NOROM = 1` のとき、X のピースの記述を読むところ（`C_PIECEREC`）で X__NOROM の記述を読む。X の番号の場所に X__NOROM の中身が入るので、slangc と同じになる。
   - 確かめること（外れたら止める）: X__NOROM が自分だけの塊で `@init_code` を持たない、X の中を指す名前や参照（ずれのあるもの）が無い、呼び方（`@param_count` など）が X と同じ、X__NOROM には X がある。
   - `lib/zxn_ide.asm` が差し替える X（いまは SLANGINIT）の、ランタイムの X__NOROM・X__LOWRAM は詰めない。IDE の始まり（IDE の IM 2、NEX の IM 1）が勝つ。`lib/zxn_ide.asm` は自分の `SLANGINIT__LOWRAM`（IDE の中）と `SLANGINIT__NEX__LOWRAM`（NEX）を持つ。
   - `ZXN_LOWRAM_RST8` は slang の版をそのまま詰める（#281 から。呼ぶ前の MMU0・1 を NextReg から読んで控え、それを書き戻す形で、`__LOWRAM` を使わない）。26d87d3 の版は `DB $ED,$91,$50,__LOWRAM`（命令の中の 1 バイトにリンカの記号）で libpack が詰められず、その間だけ `lib/zxn_ide.asm` で同じ形に差し替えていた。
   - リンカの記号に `__LOWRAM`（0000H のページ）を足した（語の形で使う）。
   - b9ecaea の組は、`__NOROM` が PRT と GETC、`__LOWRAM` が SLANGINIT と SLANGINIT__NEX（どちらも IDE の版）。SLB は 22,193 バイト（入れ物 24,576）。
   - de605f8（`#MODULE`）: `ZXN_MODULE` が増えた（部品の数 217）。部品の `; @requires next` は読み飛ばす。リンカの名前に `__MODTBL`（`ZXN_MODULE` の表。リンクが本体のコードの終わりに置く）。SLB は 22,265 バイト。
   - ea11082（slang #286〜#288）: `GETC`（ROM を使う版）が `KEY_CODE` を呼ぶ間だけ IY を 0 のバイトに向ける（CAPS LOCK の判定が局所の変数しだいにならない）。`FREAD`・`FWRITE` が読んだ・書いた数を HL に返す（IDE の包みの出口 `__RTEXIT` は AF と HL を保つので、そのまま届く）。部品の数は 217 のまま。SLB は 22,280 バイト。
   - 7a5c4a2（slang #289）: ライセンスの表示だけ。`libfloat.asm`・`libcompress.asm` の頭（最初の `; @name` より前）に注釈の行が増えたが、`parse_fragments` はそこを捨てるので、SLB は ea11082 とバイトで同じ。
6. **`lib/zxn_ide.asm` の SLANGINIT の WORK のゼロクリアを、実行時の引き算に変えた。**
   - `LD BC,__WORKEND__-__WORK__-1` は記号を 2 つ含むので、対応する形（記号 ± 定数）から外れる。

## 警告（slang に知らせたいもの）

- （SLANG-compiler 5b9b6ce で直った）NOTHL: `@calls OPEQHLDE` がライブラリに無い（OPEQHL の書き損じに見える）。いまは警告なしでパックできる。
- NOTHL は OPEQHL へフォールスルーするのに、`@calls` に OPEQHL が無い。
  - クロスコンパイラでは、NOTHL を使い OPEQHL を使わないプログラムで、NOTHL の後ろに別の関数が来るおそれがある（コンパイラが NOTHL を呼ぶことがあるかは未確認）。
