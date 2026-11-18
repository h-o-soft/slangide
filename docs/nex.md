# 単独で起動できる NEX に書き出す（EXTEND W）

エディタで **EXTEND W** を押すと、いまのテキストをコンパイルし、NextZXOS のブラウザから単独で起動できる `.NEX` を書く。実行はしない。

## 使い方

- 編集しているファイルが `HELLO.SL` なら、同じフォルダに **`HELLO.NEX`**（拡張子を `.NEX` に替えた名前）を書く。拡張子が無ければ `.NEX` を足す。
- 最下行に `Wrote HELLO.NEX (2 banks of 16K).`。大きさは 512 + 16K × バンクの数（データが無ければ 2 つで 33,280 バイト。`//#PAGE` のデータのバンクがあれば、その分増える。`docs/data.md`）。
- 書いた NEX は、IDE を出て（EXTEND Q）、ブラウザで選んで ENTER で起動する。人に渡せる。
- テキストは保存しなくてよい（いまエディタにあるテキストから作る）。保存はしない。
- 断るとき（何も書かない）:
  - 名前の無いテキスト: `Save the text with a name first (EXTEND A).`
  - NEX の名前が、編集しているファイル自身になるとき（`X.NEX` を編集しているとき）: `The NEX would be the file itself: rename it (EXTEND A).`
  - コンパイルのエラー: いつものエラーの一覧（NEX は書かない）。
- 同じ名前があれば `Overwrite HELLO.NEX (Y/N)?`。N なら何もしない。
- 書く手順はテキストの保存と同じ（`docs/editor.md`「保存」）。新しく作った作業用のファイル（`~SLC0.TMP` など）に全部書いて閉じてから、前の `HELLO.NEX` を空いている `~SLB0.TMP` などに脇に置き、作業用のファイルを `HELLO.NEX` にし、脇に置いたものを消す。途中で失敗したら `Writing HELLO.NEX failed. A file of that name is as it was.` と出て、前の `HELLO.NEX` はそのまま残る。ほかのファイル（`HELLO.TMP` などのユーザーのファイルも）には触らない。

## 単独の NEX の中身

- NEX の形は V1.2。頭の主なところ:
  - +8 要るメモリ: 0（768K）。`CONST __RAM2MB = 1;` のプログラムは 1（1792K = 2MB）で、1MB 機では NextZXOS が読み込まない。
  - +9 バンクの数 2（16K のバンク 2 と 0）。+11 枠の色 7。
  - +12 SP = `__STACKTOP`（既定 E000H）、+14 PC = ORG（既定 8000H）。
  - +135〜+137 要るコアの版 3.1.10（IDE と同じ）。
- 続けてバンク 2（8000H〜BFFFH）とバンク 0（C000H〜FFFFH）、そのあとに `//#PAGE` のデータのバンクと `#MODULE` のページのバンク（番号の順。+9 の数と +18 からの印に入る）。バンクの半分ずつ、データかモジュールのページならその中身、どちらでもなければ 8K の 0 を書く。NextZXOS の NEX ローダは、4000H にバンク 5、8000H にバンク 2、C000H にバンク 0 を置き、PC から始める。
- **ランタイムは、IDE の中で走らせるときと少し違う**。IDE の中では、始まり・STOP・フレームの見張り・ファイルの関数が IDE の予約域（FD00H〜）を使う。NEX ではそれを使わない版にする（`lib/zxn_ide.asm`）。
  - 始まり（`SLANGINIT__NEX`）: 割り込みを止め、SP を `__STACKTOP` に、**画面を IDE の中で走らせるときと同じにする**（ULA を出し、タイルマップを消し、絵を消して白地に黒、属性 38H）、WORK を 0 にし、初期化して `MAIN` を呼ぶ。`MAIN` から戻ったら `STOP()` と同じ。
  - `STOP()`（と `MAIN` の終わり）: **NextZXOS に戻る**。IDE の EXTEND Q と同じソフトリセット（LSX-Dodgers Next と同じ）: ULA を出し、タイルマップを消し、NextReg 8CH と 1FFD・7FFD を 0 にして、NextReg 02H に 1。NextZXOS が起動し直す（戻り先は、NextZXOS の起動のときの説明の画面。IDE の EXTEND Q と同じ。ブラウザのいた所ではない。11 月 9 日に実機で確かめた）。キーは待たない（画面を見せたいプログラムは、終わる前に自分でキーを待つ。`INKEY(1);` など）。
  - （11 月 9 日まで、slangc の zxn と同じく止まっていた。終わったら NextZXOS に戻るように変えた。）
  - 関数の入口のフレームの見張り（`CALL __IYCHK`）は残すが、何もしない（`__IYCHK__NEX` は RET だけ）。
  - ファイルの関数（`FOPEN` など）は、slangc の zxn の元の版（`FOPEN__ORIG` など。一時、`lib/zxn_ide.asm` の `EXX` の無い版を使った。slang #273 で本体が直った）。
  - 中断のキー（BREAK）は効かない（IDE がいないため）。
- コンパイラは、NEX のときだけ、ランタイムの名前 X を「X__NEX」「X__ORIG」「X」の順に探す（`C_SLBLOOKUP`）。
- メモリは全部プログラムのもの（`docs/pages.md` の「単独の NEX」）。8000H〜FCFFH にコード・WORK・スタックを収める約束は、IDE の中と同じ（同じプログラムが両方で動くように）。FD00H〜FFFFH は 0。

## 中の作り

- エディタ（`src/editor/EDITOR.ASM` の `E_CMD_NEX`）: 名前と今のフォルダを確かめ、ユーザーのページ（U4〜U7）を 0 で埋めてから、`IDE_MODE` = `IDE_NEXOUT` でコンパイラへ。
- コンパイラ: 前処理の初めに `IDE_MODE` を見て `CD_NEXOUT` を立てる。コンパイルとリンクのあと、実行せずに戻る。map を作るときに、IDE ブロックの `IDE_PC`（ORG）と `IDE_SP`（`__STACKTOP`）を書く。`__RAM2MB` は `IDE_WIDE`。
- エディタ（`src/editor/EFILE.ASM` の `E_WRITENEX`）: 戻ったところで、NEX の頭を PG_DATA に作り、保存と同じ手続き（`E_OPENTMP`、`E_WRITEPAGES`、`E_SAVEFILE_SYNC`）で、頭（512 バイト）と U4〜U7（32K）を書く。
- 書いたあと、ユーザーのページには単独用に組んだものが残る。次の EXTEND R は、IDE 用に組み直してから走らせる。
