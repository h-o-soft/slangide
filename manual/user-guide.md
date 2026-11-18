# SLANG IDE ユーザーズマニュアル

SLANG IDE の使い方の全部です。はじめての人は、先に [README.md](README.md) の「はじめの一歩」を見てください。

- SLANG の書き方は [language.md](language.md)、画面・キー・メモリのページなどの関数は [library.md](library.md) にあります。
- 見本のプログラムの説明は [samples.md](samples.md) にあります。

## 用意するもの

- ZX Spectrum Next。コア 3.1.10 以上、NextZXOS 2.08 以上です。メモリは 1MB でも 2MB でもかまいません。
- 書き込める SD カード。IDE は `C:/SLANGIDE/` に、自動保存とセッションの記録を書きます。

## 置き方と起動

1. SD カードの `C:/SLANGIDE/` に `SLANGIDE.NEX` を置きます（フォルダが無ければ作ります）。配布 zip（`SLANGIDE-<版>.zip`）の中の `SLANGIDE` フォルダの中身を、そのままコピーすれば済みます。
2. 見本のプログラム（`.SL`）と、見本が使うデータのファイルも、同じフォルダに置きます。どこに置いてもかまいませんが、はじめはここが楽です。配布 zip の `SLANGIDE` フォルダには、どちらも入っています。
3. NextZXOS のブラウザで `SLANGIDE.NEX` を選んで ENTER。エディタが出ます。

起動できないとき:

- `SLANG IDE: startup failed` と `(core, NextZXOS version, memory, pages 30-55 or NEX file).` が出たときは、コアや NextZXOS の版、メモリが足りないか、IDE が使うメモリのページ（30〜55）をほかのソフトが使っています。**Next をリセットしてから**、もう一度起動してください。
- 前に走らせたプログラムが IDE に戻らずに終わっていたとき（電源を切った、リセットした）は、起動したところで `The last run did not return to the IDE.` と `Restore the text autosaved before it (Y/N)?` と聞かれます。Y を押すと、走らせる直前に自動保存したテキストがエディタに戻ります（`Restored.`）。

## はじめてのプログラム

`HELLO.SL` を開いて、走らせて、NEX にするまでです。

1. **EXTEND L**（CAPS SHIFT と SYMBOL SHIFT を一緒に押してから L）: ファイルの一覧（ファイラー）が出ます。↑ ↓ で `HELLO.SL` を選んで ENTER。
2. **EXTEND R**: コンパイラの画面のあと、プログラムが画面に表を書き、`PRESS A KEY` でキーを待ちます。キーを押すとエディタに戻り、最下行に `Run ended: END` と出ます。
3. **EXTEND V**: いま走らせたプログラムの画面を、もう一度見られます。キーで戻ります。
4. `PRINT("HELLO, WORLD!", /);` の行の `HELLO, WORLD!` を書き替えて、もう一度 EXTEND R。
5. **EXTEND S**: 保存します（最下行に `Saved n bytes.`）。
6. **EXTEND W**: `HELLO.NEX` を書きます（`Wrote HELLO.NEX (2 banks of 16K).`）。
7. **EXTEND Q**: IDE を終えます。NextZXOS のブラウザで `HELLO.NEX` を選んで ENTER すると、IDE が無くても同じプログラムが動きます。終わると NextZXOS に戻ります（起動したときの画面）。

## エディタの画面

- 80 桁 × 24 行です。上の 22 行がテキスト、23 行目が状態の行（ファイル名、変更の印 `*`、行、桁、長さ、EXTEND のコマンドの一覧）、24 行目がメッセージの行です。
- テキストは 64K までです（越えると `The text is full`）。改行は CR、LF、CR LF のどれでも読めます。
- 長い行は、横に送って見せます。
- 色: 行の終わりに黄色の印（↵ の形）、TAB は黄色の → の印、ほかの制御文字はマゼンタの `?`、テキストの終わりにシアンの `[EOF]` が出ます。最下行のメッセージは、エラーのとき（`Not found.`、保存の失敗、コンパイルのエラーの数など）だけ赤になります。

## エディタのキー

| キー | 動き |
|---|---|
| 文字 | 入れる |
| CAPS 5〜8（← ↓ ↑ →） | カーソルを動かす |
| DELETE（CAPS 0） | 前の 1 文字を消す |
| GRAPH（CAPS 9） | カーソルの文字を消す |
| EDIT（CAPS 1） | 行末へ。行末にいるときは行頭へ |
| TRUE VIDEO / INV VIDEO（CAPS 3 / 4） | 21 行ずつ上 / 下へ |
| CAPS LOCK（CAPS 2） | 大文字に固定する / 戻す |
| ENTER | 改行 |
| BREAK（CAPS SHIFT + SPACE） | 入力欄や確認を取りやめる |
| EXTEND（CAPS SHIFT + SYMBOL SHIFT）の後の文字 | 下のコマンド |

キーを押し続けると、0.5 秒後から 1 秒に約 17 回くり返します。

## コマンド（EXTEND の後の文字）

| 文字 | 動き |
|---|---|
| R | コンパイルして走らせる。終わるとエディタに戻り、最下行に結果を出す（下の「走らせる」） |
| C | コンパイルだけする（走らせない） |
| E | 最後のコンパイルの、最初のエラーの行へ |
| W | ブラウザから起動できる NEX を書く（下の「NEX にする」） |
| V | 最後に走らせたプログラムの画面を見る（キーで戻る） |
| S | 保存（名前がまだ無ければ A と同じ） |
| A | 名前を付けて保存 |
| L | ファイルの一覧（ファイラー。開く、リネーム、削除、コピー、移動） |
| F | 文字列を探す。カーソルの後ろから探し、無ければ頭から |
| N | 次を探す |
| G | 行の番号を入れて、その行へ |
| D | カーソルの行を消す |
| M | マップ（関数・変数・定数・ラベルのアドレスの一覧） |
| X | カーソルの行のコードのアドレス |
| T | テストの画面（P でメモリのページのマップ。ふだんは使いません） |
| Q | IDE を終える。保存していない変更があれば、先に確かめる |

- **M**（マップ）: 1 で書いた順、2 で名前の順、3 でアドレスの順に並べます。文字を押すと、その文字で始まる名前へ移ります。ENTER で、その名前を定義した行へ移ります。BREAK で戻ります。コンパイルの後でテキストを変えていると、「行がずれているかもしれない」と断ってから出します。
- **X**: コンパイルの後でテキストを変えていると `Compile first` と出ます。

## ファイラー（EXTEND L）

今のフォルダの、フォルダとファイルが並びます。

```
../                                        上のフォルダ（出ないこともあります）
SUB/                                       フォルダ
HELLO.SL                          430      ファイルと大きさ（64K 以上は K）
...
FILES  C:/SLANGIDE   entries: 19
ENTER open  EDIT up  : go to  R rename  D delete  C copy  M move  BREAK back
```

| キー | 動き |
|---|---|
| ↑ ↓、CAPS 3 / 4 | 選ぶ。CAPS 3 / 4 は 1 画面ずつ |
| ENTER | フォルダなら入る。ファイルなら開く |
| EDIT（CAPS 1。Next のキーボードでは Shift+1） | 一つ上のフォルダへ |
| `:` | パスか名前を打つ。フォルダなら移る（`D:/`、`/GAMES`、`..` など）。ファイルなら開く |
| R | リネーム（同じフォルダの中だけ） |
| D | 削除（ファイルだけ。`Delete NAME (Y/N)?` と聞く） |
| C | コピー（行き先の名前かパス。フォルダを入れると、同じ名前でその中へ） |
| M | 移動（C と同じ） |
| BREAK | 何も開かずにエディタへ戻る |

- 並びは、`..`、フォルダ、ファイルの順です。それぞれ名前の順で、大文字と小文字は区別しません。隠し・システムの属性のものは出ません。一覧は 400 項目までです（越えると `List full`）。
- 開くときに保存していない変更があれば、先に確かめます。開ける名前は 34 文字までです。
- コピーと上書きは、途中で失敗しても、元のファイルと前の行き先のファイルが残るように行います。違うドライブへの移動は、コピーして読み比べてから元を消します。
- フォルダは、コピーも削除もできません（リネームと、同じドライブの中での移動だけできます）。
- IDE が使っているもの（`SLANGIDE.NEX`、`C:/SLANGIDE/AUTO0.SL` などの自動保存とセッションの記録、`C:/SLANGIDE` フォルダ、IDE を起動したフォルダ、編集しているファイルのフォルダとその上）は、消したり動かしたりできません（`Used by the IDE`）。

## 今のフォルダ

- **今のフォルダは、編集しているファイルのフォルダです。** 保存、`#INCLUDE`、`#ASM` の `include "ファイル",B`、`//#PAGE` のファイル、プログラムの `FOPEN` は、ここから読み書きします。
- ファイラーで別のフォルダのファイルを開くと、そこが今のフォルダになります。
- IDE を起動したときは、`SLANGIDE.NEX` を起動したフォルダです。
- 自動保存とセッションの記録は、いつも `C:/SLANGIDE/` に書きます。

## 保存

- **EXTEND S** で保存、**EXTEND A** で名前を付けて保存します。A で入れられるのは名前だけです。別のフォルダに保存するときは、ファイラーでそのフォルダのファイルを開いてからにします。
- 保存は、新しい作業用のファイル（`~SLC0.TMP`〜`~SLC9.TMP`）に全部書いてから、名前を入れ替えます。途中で失敗しても（SD カードがいっぱいなど）、前のファイルはそのまま残ります。変更の印も残るので、もう一度保存できます。
- 作業用の名前（`~SLC0.TMP` など）を保存先の名前にすると、保存は失敗します。テキストは失われません。
- 名前は 34 文字までです。

## 走らせる（EXTEND R）

1. エディタは、テキストを `C:/SLANGIDE/AUTO0.SL` か `AUTO1.SL` に自動保存します（自分で保存したファイルとは別です。自動保存が書けないときは走らせません）。
2. コンパイラの画面（`SLANG compiler`）が出ます。エラーがあれば一覧が出て、キーを押すとエディタの最初のエラーの行に戻ります。最下行には `Errors: n. First at line m` と出ます。
3. エラーが無ければ、プログラムが走ります。画面は ULA の 32 桁 × 24 行で、白地に黒の字です。
4. 終わるとエディタに戻ります。カーソルの位置と変更の印は、そのままです。最下行に結果が出ます。

| 結果 | 理由 |
|---|---|
| `Run ended: END` | `MAIN` の終わりまで来た |
| `Run ended: STOP` | `STOP()` を呼んだ |
| `Run ended: BREAK` | BREAK（CAPS SHIFT + SPACE）を 0.5 秒押し続けた |
| `Run ended: FRAME` | 関数の呼び出しが深すぎて、ローカル変数の場所（IY の領域）が足りなくなった。再帰を浅くするか、`CONST __IYSIZE` で広げる（[language.md](language.md)） |
| `The run was refused (see the screen before).` | 走らせる前に断った（自動保存が書けない、2MB が要るのに無い、など）。理由はコンパイラの画面に出る |

- 走っている間に開いたままのファイルは、戻ったときに IDE が閉じます。
- 戻ったら、IDE は CPU の速さ（28MHz）、Layer 2、Copper、スプライト（全部隠す）、割り込み、AY の音などを決まった状態に戻し、エディタの画面を出し直します。
- プログラムが IDE を壊したときは、IDE が自分を読み直します。読み直せないときは `The program damaged the IDE and it could not be reloaded.` と出て終わります。テキストは自動保存（`C:/SLANGIDE/AUTO0.SL` か `AUTO1.SL`）にあります。
- 戻ってこない（止まった）ときは、Next をリセットして IDE を起動し直してください。起動したときに、自動保存から戻すかを聞かれます（上の「置き方と起動」）。

## NEX にする（EXTEND W）

- いまのテキストをコンパイルして、ブラウザから起動できる NEX を書きます。走らせはしません。テキストを保存していなくてもかまいません。
- 名前は、編集しているファイルの拡張子を `.NEX` に替えたものです（`HELLO.SL` なら `HELLO.NEX`）。同じフォルダに書きます。
- 最下行に `Wrote HELLO.NEX (2 banks of 16K).` と出ます。`//#PAGE` のデータがあれば、そのバンクの分だけ増えます。
- 同じ名前があれば `Overwrite HELLO.NEX (Y/N)?` と聞きます。途中で失敗しても、前の `HELLO.NEX` は残ります（`Writing HELLO.NEX failed. A file of that name is as it was.`）。
- 書かないとき: 名前の無いテキスト（`Save the text with a name first (EXTEND A).`）、`X.NEX` そのものを編集しているとき、コンパイルのエラーがあるとき。
- NEX は人に渡せます。動きは IDE の中と同じですが、違うところがあります。
  - **終わると NextZXOS に戻ります**（ソフトリセット。起動したときの画面）。キーは待たないので、画面を見せたいプログラムは、終わる前に `INKEY(1);` などでキーを待ってください。
  - BREAK は効きません。
  - `CONST __RAM2MB = 1;` のプログラムの NEX は、2MB の Next でないと NextZXOS が読み込みません。
- **NEX を人に配るとき**: NEX には SLANG のランタイム（と IDE の部品）が入ります。
  - OGINO Hiroshi が権利を持つ部分（SLANG IDE と、SLANG のランタイムのうち OGINO Hiroshi が書いた部分）については、著作権とライセンスの表示を付けなくてかまいません。
  - ただし、ランタイムには第三者のものも入っています（たとえば FLOAT の部品は z80float 由来で、Apache License 2.0 です）。これらの表示は免除されません。
  - なので、NEX を配るときは、配布 zip の中の `LICENSE-SLANG.txt` と `LICENSE-APACHE-2.0.txt` を一緒に付けてください。どの部品が入ったかを調べなくて済みます。詳しくは配布 zip の中の `THIRD_PARTY_NOTICES.md` にあります。

## データのファイル（`//#PAGE`）

絵・音・マップなどのファイルを、決まったメモリのページに読み込んだ状態で、プログラムを始められます。

```
//#PAGE 40 MSG.BIN
MAIN()
BEGIN
  ZXN_SET_BANK_8K(2, 40);       // 4000H にページ 40
  ...
  ZXN_SET_BANK_8K(2, 10);       // 画面のページに戻す（PRINT の前）
END;
```

- 行の頭に `//#PAGE ページ ファイル名` と書きます。ページは 30〜55、ファイル名は名前だけです（編集しているファイルのフォルダに置きます）。16 行まで書けます。
- ファイルはページの頭から入り、8K を越えると次のページへ続きます。ページの残りは 0 です。
- EXTEND R・C・W のたびに読み直します（ファイルを変えたら、そのまま効きます）。EXTEND W では、NEX の中にも入ります。
- PC の SLANG コンパイラにとっては、ただのコメントです。nexcreator で同じことをするには、設定に `!MMU./ファイル名,ページ,$0000` と書きます。
- 読めないとき（最下行に出て、コンパイルしません）: `//#PAGE line n: write //#PAGE page name, page 30-55, a name only.`、`//#PAGE: 16 lines at most.`、`Data file NAME: cannot be read.`、`Data file NAME: goes past page 55.`、`Data file NAME: overlaps another //#PAGE.`

## メモリ

- プログラムは 8000H から始まります。コード、変数（WORK、既定は D000H）、スタック（既定は E000H から下へ 1K）は、**8000H〜FCFFH** に収めます（コンパイラが確かめます）。FD00H〜FFFFH は IDE が使います。
- 4000H〜5FFFH は ULA の画面（ページ 10）、6000H〜7FFFH はページ 11 です。
- **ユーザーのページ**（プログラムが自由に使える 8K のページ）は **30〜55** です（16K のバンクでは 15〜27）。IDE は起動したときにここを確保し、プログラムに渡します。`ZXN_SET_BANK_8K(2, ページ)` で 4000H〜5FFFH に出して読み書きします（使い終わったら `ZXN_SET_BANK_8K(2, 10)` で画面に戻します）。
- **2MB**: ソースに `CONST __RAM2MB = 1;` と書くと、ユーザーのページが 30〜185 になります。2MB の Next でだけ動きます（1MB では `Needs a 2MB Next, pages 56-185 free (CONST __RAM2MB).` と出て、走らせません）。

## つまずきやすい所

**画面と表示**
- **文字の画面は 32 桁 × 24 行で、スクロールしません。** 24 行を越えて `PRINT` すると、画面の外（属性や NextZXOS の変数）に書いてしまいます。`LOCATE` で場所を決めて書いてください。
- 字は ROM の字で、ASCII（32〜127）だけです。日本語は出ません（コメントには書けます）。
- Layer 2・スプライト・タイルマップは、文字の画面に重なります。透明の色（Layer 2 とスプライトは E3H、タイルは `ZXN_WRITE_REG($4C, n)` の番号）の所だけ、下が見えます。

**キーと数**
- `INKEY` の文字のキーは小文字で来ます（`'a'`）。大文字と比べるなら、32 を引いてからにします。
- いくつものキーを同時に見るなら `GETKEY` を使います（キーの行。押すと 0）。
- `RND(n)` は 0〜n−1 です。表か裏かは `RND(2)` です（`RND(1)` はいつも 0）。
- 行の入力（`INPUT`、`GETL`、`GETLIN`、`LINPUT`）は、Next では何もしません。
- 整数は 16 ビットの符号なしです。負の数と比べるときは、`.<.` などの符号付きの比較を使います（[language.md](language.md)）。

**メモリ**
- **MMU3（6000H〜7FFFH）と MMU7（E000H〜FFFFH）を付け替えないでください。7FFD・1FFD のポートも書かないでください。** IDE の戻り口と割り込みの表が FD00H〜にあります。
- **ユーザーのページは 30〜55 です。** それ以外のページは、IDE や NextZXOS が使っています。
- MMU2（4000H）を付け替えたら、`PRINT` やファイルの関数を呼ぶ前に、ページ 10 に戻してください。
- **`//#PAGE` に書くのはページの番号（30〜55）で、アドレスではありません。** 決まったアドレスで動くデータ（Arkos の曲など）は、ページからコピーします（`MUSIC.SL`）。
- 決まったアドレスに置くもの（B000H〜、E000H〜など）が、プログラムのコードや変数と重ならないかは、コンパイルの後のマップ（EXTEND M）で確かめられます。
- タイルマップとタイルの絵は 6000H〜7FFFH（ページ 11）に置きます。**IDE の中では、タイルマップのレジスタは IDE の画面の値で始まる**ので、使うものは全部設定してください（[library.md](library.md)）。

**ファイル**
- `FOPEN` が失敗したかは、すぐ後に `GETREG()` を呼んでから `^CARRY` で見ます（`GETREG()` を忘れると、前の値のままです）。
- 開いたファイルは `FCLOSE` で閉じてください（IDE の中では、閉じ忘れたものを戻ったときに IDE が閉じます）。同時に開けるのは 8 つまでです。
- 保存の名前に、IDE の作業用の名前（`~SLC0.TMP`〜`~SLC9.TMP`、`~SLB0.TMP`〜`~SLB9.TMP`）は使えません。保存が失敗します（テキストは失われません）。

**動き方**
- **IDE の中は 28MHz です。NEX は NextZXOS の設定の速さで始まります。** 回数で時間を測るプログラムは、NEX にすると速さが変わります。時間は `ZXN_VSYNC()`（1 フレーム、50 分の 1 秒）で数えるか、最初に `SET_CPU_SPEED(3)` を呼んでください。
- **`ZXN_SETIM2` で自分の割り込みにすると、その間は BREAK が効きません。** 終わるためのキーを用意してください。
- **NEX は終わるとすぐ NextZXOS に戻ります。** 画面を見せたいなら、終わる前にキーを待ってください。
- 音を鳴らしたまま終わらないでください（終わる前に AY の音量を 0 にします）。IDE の中では、戻ったときに IDE が止めます。
- PC の SLANG コンパイラ（slangc）と少し違うところがあります（[language.md](language.md) の終わり）。

## メッセージ

エディタとファイラーの最下行に出るメッセージのうち、失敗や注意を知らせるものです。コンパイラのエラーは [language.md](language.md) の「エラー」、`#ASM` のエラーは [asm.md](asm.md) にあります。

| メッセージ | 理由・対策 |
|---|---|
| `The text is full (64K).` | テキストは 64K まで。ファイルを分けて `#INCLUDE` する |
| `Could not load it all (64K at most): the text is empty now.` | 64K を越えるファイルは読めない |
| `No such file. The text is unchanged.` | その名前のファイルが無い |
| `Save failed. The file on the card is as it was.` | 書けなかった（カードがいっぱい、など）。前のファイルは残っている |
| `A name only. To save in another folder, open it with EXTEND L first.` | EXTEND A に書けるのは名前だけ。別のフォルダへは、ファイラーでそのフォルダを開いてから |
| `No folder for saving: open or choose a file with EXTEND L.` | どのフォルダに書くか決まっていない |
| `The text is not saved. Go on anyway (Y/N)?` | 保存していない変更がある |
| `The NEX would be the file itself: rename it (EXTEND A).` | `X.NEX` そのものを編集しているので、NEX を書けない |
| `Compile first: the text changed (or was never compiled).` | EXTEND M（マップ）の前にコンパイルする |
| `Map of the last compile: the text changed since, the lines may be off.` | マップは前のコンパイルのもの。行がずれているかもしれない |
| `No error line from the last compile.` | EXTEND E で戻るエラーの行が無い |
| `Not found.` | EXTEND F で探した文字列が無い |
| `Write failed (is the card full?). Nothing was changed.` | ファイラーのコピーで書けなかった |
| `Move failed (is the name taken?).`、`Rename failed (is the name taken?).` | 行き先に同じ名前がある、など |
| `Folders move only on the same drive.` | フォルダは別のドライブへ動かせない |
| `Copied, but the source stays (it could not be deleted).` | 別のドライブへの移動で、コピーはできたが元を消せなかった |
| `Used by the IDE: not that one.` | IDE が使っているもの（`SLANGIDE.NEX`、`AUTO0.SL`・`AUTO1.SL`、`SESS0.DAT`・`SESS1.DAT`、`C:/SLANGIDE` フォルダ）は、消したり動かしたりできない |
| `Name too long for the editor (34 characters at most).`、`Path too long (63 characters at most).` | 名前やパスが長すぎる |
| `The file's folder is gone: back in the IDE's folder (save asks a name).` | 編集していたファイルのフォルダが無くなった |
| `No free work name (~SLC0.TMP .. ~SLC9.TMP are all there).` | 作業用のファイルの名前が全部使われている。`~SLC*.TMP` を消す |
| `Warning: SOURCE.MAP was not written.` | マップのファイルを書けなかった（コンパイルと実行はできている） |
| `Warning: the session record could not be updated.` | セッションの記録を書けなかった。次の起動で「戻すか」を聞かれないことがある |
| `Your text is in C:/SLANGIDE/AUTO0.SL or AUTO1.SL. Press a key to exit.` | IDE が続けられなくなった。テキストは自動保存にある |

## IDE を終える

**EXTEND Q** で終えます。保存していない変更があれば、先に確かめます（`The text is not saved. Go on anyway (Y/N)?`。Y で保存せずに終えます）。IDE はソフトリセットで NextZXOS に戻ります（起動したときの画面）。
