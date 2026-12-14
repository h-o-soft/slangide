# libpack（ランタイム断片のパック）

`tools/libpack.py` は、SLANG-compiler のランタイム断片をパックして SLB ファイル（ZX Spectrum Next 用 `SLANGZXN.SLB`、X1 用 `SLANGX1.SLB`）を生成する。バイナリ形式の詳細は `docs/slb-format.md` を参照すること。

```sh
AILZ80ASM=/path/to/AILZ80ASM SLANG_HOME=/path/to/SLANG-compiler python3 tools/libpack.py --output build/SLANGZXN.SLB \
    --report build/libpack.txt --cache build/cache
```

- 入力（zxn）: `runtime/` 配下の `core.asm`、`libfloat.asm`、`libzxn_base/print/input/file/nextdaw/norom.asm`（`zxn.env` の順序。`norom` は `e99183d` から追加）および `lib/zxn_ide.asm`（IDE 用差し替え定義）。
- 1 回の生成に約 90 秒を要する（AILZ80ASM を約 520 回呼び出す）。`--cache` を指定すると、入力が同一であればキャッシュを再利用する。

## パック結果（2026-11-07 時点・Next 用 `SLANGZXN.SLB`）

| 項目 | 値 |
|---|---|
| 断片数 | 202（差し替え元の `FOPEN__ORIG` 等 6 件を含む）。単独 NEX 出力対応後は 205（`SLANGINIT__NEX`、`STOP__NEX`、`__IYCHK__NEX` を追加） |
| ブロック数（PC 側でアセンブル・検証する単位） | 170 |
| ピース数（リンク単位） | 204（断片 202 + `@init_code` 2） |
| コード合計サイズ | 5,524 バイト |
| SLB ファイルサイズ | 19,992 バイト（3 ページ。最新サイズは下記「ランタイム更新履歴」参照） |
| 拒否数 | 0 |
| フォールスルー | 18 + 空エントリ 2（`NOTHL`、`SLSHIFTHLDE`）。11 月 8 日以降は 17（`FLOGY` を `lib/zxn_ide.asm` で差し替えて `FLOG` へのフォールスルーを解消。現在は本体の `FLOGY`（slang #270 修正済み）で 17 を維持） |
| 断片をまたぐ `JR` / `DJNZ` | 18。`PCHR` を一時差し替えしていた期間は 17（`JR PRT` を `JP PRT` へ変更）。現在は 18（本体 `PCHR`（slang #272）の `JR NZ,PRT`） |
| ランタイム取得元 | `$SLANG_HOME/runtime`（`--runtime` または `$SLANG_RUNTIME` で別パス指定可能）。SLANG-compiler の `main` を `git archive` で取得したもので、テスト用 `slangc` と同一ソースツリーを使用する。現在のベースコミットは `add1bfe`（過去履歴: `612d67c` → `2014db3` → `df24e85` → `e99183d` → `26d87d3` → `b9ecaea` → `de605f8` → `ea11082` → `7a5c4a2` → `ae5d8d4` → `da649ac` → `f2ff84b` → `768821d` → `3d10ed1` → `add1bfe`）。それ以前は SLANG-compiler の作業ツリー（開発ブランチを含む）を使用していた |
| 差し替え元（`__ORIG`） | ファイル系 6 断片（`FOPEN__ORIG` 等）。一時的に `FOPEN`・`FREAD`・`FWRITE`・`FSEEK` は `lib/zxn_ide.asm` の `EXX` なし版 `FOPEN__NEX` 等を呼び出していたが、slang #273 で本体修正されたため元へ戻した |

### slangc とのサイズ比較

.NET 8 ビルドの `slangc` でコンパイルしたプログラムのランタイム部（`RUNTIME_INIT`〜`SLANG_PROG_END`）と、同一断片を `libpack.link` でリンクした場合のサイズを比較した。

| プログラム | slangc | libpack | 差分 |
|---|---|---|---|
| HELLO（`PRINT("HELLO",/)`） | 147 | 147 | 0% |
| game_nomusic | 2,044 | 2,164 | +5.9% |

`game_nomusic` の増分は、IDE 用ファイル関数のラッパー（`FOPEN__ORIG`、`FCLOSE__ORIG`、`FREAD__ORIG`、`__RTEXIT`）のみによるものである（計測時点。その後一時的に `FOPEN__ORIG`・`FREAD__ORIG` を `FOPEN__NEX`・`FREAD__NEX` へ差し替えていた期間がある）。

## 設計判断（初期設計からの変更点）

1. **リンク単位をブロックからピースへ変更した。**
   - 初期実装ではブロック（フォールスルーや `JR` で連結された断片の集合）単位でリンクしていたが、未使用断片まで取り込まれ、`slangc` 比で `HELLO` が +34%、`game_nomusic` が +25% 肥大化した。
   - ブロックは「PC 側でアセンブルし、再配置箇所を 2 通りの方法でクロスチェックする検証単位」として残し、リンク自体は断片単位（ピース）で行うようにした。
   - ピースをまたぐ `JR` はリンク時に相対変位を再計算する。ピース番号順に配置するため、途中の未使用ピースが抜けても距離が縮むだけで必ず到達可能である。

2. **`#if exists X` は、`#else` 側が `X` を自己定義していれば `#else` 側を採用する。**
   - `libfloat` の `f24add` と `f24mul` はどちらも `#else` 内に `return_CDE` を持っている。
   - 初期設計では常に「`X` が存在する」とみなしていたため、`f24mul` のみを使うプログラムにも `f24add`（225 バイト）がリンクされてしまっていた。
   - `#else` 側を採用することでそれぞれが単独完結できるようになった。2 つ目の `return_CDE` は `return_CDE__f24mul` へリネームする（動作は同一）。
   - `#else` 側が `X` を定義しない場合は、初期設計どおり「`X` が存在する」とみなして `X` を持つピースへ依存させる。

3. **`EQU` や `@works` のみを持つ空断片（`ZXNCALLS`、`ZXNDAWCALLS`、`ZXNWORK`）は次へフォールスルーしないものとして扱う。**
   - コード・定義が一切ない純粋な空断片（`NOTHL`、`SLSHIFTHLDE`）は別名エントリとして次の断片へフォールスルーする。

4. **フォールスルーと `@calls` 宣言の不一致はエラー停止ではなく警告とした。**
   - 初期設計では不一致をエラーとしていたが、libpack 側で必ず後続ピースを依存関係へ追加するため安全側に倒れる。

5. **ライブラリ内に存在しないシンボルへの `@calls` 指定はエラー停止ではなく警告とした。**
   - クロスコンパイラ（`RuntimeManager.MarkUsed`）も同様に無視している。

6. **`lib/zxn_ide.asm` の `SLANGINIT` における WORK 領域のゼロクリアを実行時減算に変更した。**
   - `LD BC,__WORKEND__-__WORK__-1` は 1 式に外部シンボルを 2 つ含むため、再配置の対応形式（シンボル ± 定数）から外れるためである。

7. **ROM 非使用版（`X__NOROM`、slang #279 `zxn.env` の `norom`）と 0000H〜3FFFH RAM 化版（`X__LOWRAM`、#280 `lowram`）は、バリアント置換テーブルとして実機リンカへ渡す。**
   - `slangc` は、ソースに `CONST __NOROM = 1;` があると、断片 `X` の中身（コードおよび `@calls`・`@works` 等の属性）を `X__NOROM` の内容で置換しつつ、シンボル名と出力順は `X` のまま維持する。これにより、`X` へフォールスルーする断片（`PHEX` → `PRT`）や `X` へ分岐する `JR`（`PCHR`・`CRDISP` の `JR PRT`）も置換先へ正しく到達する。
   - libpack は `X` と `X__NOROM` の双方をピース化し、置換ペア `(X, X__NOROM, フラグ)` を SLB のバリアント置換テーブルへ格納する（`docs/slb-format.md`）。実機リンカは `CONST __NOROM = 1` 指定時、ピース記述を読み込む処理（`C_PIECEREC`）で `X` の代わりに `X__NOROM` の記述を読み込む。配置位置は `X` の番号のままとするため、`slangc` と同一のリンク結果が得られる。
   - パック時の検証条件（違反時はエラー終了）: `X__NOROM` が単独ブロックであり `@init_code` を持たないこと、`X` の中を指すシンボルおよび `X` 内部へのオフセット付き参照が存在しないこと、呼び出し規約属性（`@param_count` 等）が `X` と一致すること、対応する `X` が存在すること。
   - `lib/zxn_ide.asm` が差し替える断片（現在は `SLANGINIT`）については、ランタイム側の `X__NOROM`・`X__LOWRAM` は取り込まず、IDE 側のスタートアップ（IDE 実行時は IM 2、単独 NEX は IM 1）を優先する。`lib/zxn_ide.asm` 自身が `SLANGINIT__LOWRAM`（IDE 内実行用）と `SLANGINIT__NEX__LOWRAM`（単独 NEX 用）を定義する。
   - `ZXN_LOWRAM_RST8` は slang 本体版をそのまま取り込む（#281 以降。呼び出し前の MMU0・1 を NextReg から読み取って退避・復帰する実装になり、`__LOWRAM` シンボルを使わなくなった）。`26d87d3` 時点の実装は `DB $ED,$91,$50,__LOWRAM`（命令内 1 バイトにリンカシンボルを使用）だったためパックできず、その期間のみ `lib/zxn_ide.asm` で差し替えていた。
   - リンカ定義シンボルに `__LOWRAM`（0000H のページ番号。ワード参照形式）を追加した。

8. **X1 ターゲット（`--env x1`、`lib/x1_ide.asm`）では、差し替え元をすべて `NAME__ORIG` として保持し、バリアント置換ペア `(X, X__ORIG, 4)` を生成する（`KEEP_ORIGINALS`、`ALONE_VARIANT`）。**
   - X1 版の `ESC C`・`ESC W` は IDE 非依存の単独 `.COM` を出力するため、IDE 用ランタイム断片を含めてはならない。ランタイム断片同士はピース番号で相互参照する（`PSTR` → `PRT` 等）ため、`__NEX` / `__ORIG` を名前再検索するだけでは不十分である。そこで項目 7 と同じバリアント置換機構を用い、単独リンク時には実機リンカが `CV_VARIANTS` の bit 2 に従って `X` の代わりに `X__ORIG` を読み込む。
   - 置換を安全に行うため、元断片から差し替え対象への `JR`（`PCHR`・`CRDISP` の `JR PRT`）は `JP` へ変換し、差し替え対象へフォールスルーする断片（`PHEX` → `PRT`）の末尾には `JP X` を追加する（いずれの版が配置されても正しく到達する）。`DJNZ` や差し替え対象の別名エントリはエラーとして拒否する。
   - 単独リンク用の `__IYCHK` には `lib/x1_ide.asm` の `__IYCHK__ORIG`（`RET` のみ）を使用する。
   - Next 版（`lib/zxn_ide.asm`）は従来方式を維持する（IDE ラッパーから呼ばれる元断片のみ `__ORIG` として残し、`EXTEND W` 時は `__NEX`・`__ORIG` を名前検索する）。

9. **ブロック末尾の `DS` 領域もブロックのバイナリサイズに含めるようにした。**
   - アセンブラは末尾の `DS` をバイナリ出力しない。そのため X1 の `FPUTC`（`RET` の直後に `.fputbuf: DS 1` を持つ）のピースが 1 バイト短くなり、`.fputbuf` が次ピースの先頭を指して上書きしてしまう不具合が発生した。ブロック末尾に終端マーカーを配置し、そこまで 0 埋めして含めることで解消した。`SLANGZXN.SLB` には末尾 `DS` を持つブロックがないためバイト列は変化しない。

10. **ワーク領域の別名 `EQU`（`NAME EQU W`、`NAME EQU W + n`、ここで `W` は `@works` 名）は、当該断片内の使用箇所を `W` / `W + n` へ展開してからアセンブルする（`inline_work_aliases`）。**
    - `SOROBAN` の `SORO_HEIHOUKON EQU SORO_VAR_Y` がこの形式である。以前は、ワークを移動して再アセンブルする差分検出では再配置対象として検出される一方、ソース解析側では定数とみなして不一致エラーになっていた。
    - `+ n` を伴う別名は加算として安全な文脈（前が先頭・`,`・`(`・`+`、後が末尾・`,`・`)`・`+`・`-`）でのみ展開し、`NAME * 2` のような式を含む断片は拒否する（env パックでは除外対象）。
    - 別断片からの参照は従来どおり未定義シンボルとして拒否する。

11. **SLB のシンボルテーブルには、エントリ（`@name`・`@alias`）とデータラベルのみを収録する（`data_labels`、`write_slb`）。**
    - データラベルとは、ラベル定義行または直後の命令行が `DB`・`DW`・`DS` 等であるラベルを指す。エントリ以外のコードラベルは収録しない（`docs/slb-format.md`「シンボルテーブル」参照）。PC 側のリンク・テスト用オブジェクト `Library.names` は引き続き全シンボルを保持する。

12. **`; @lib NS` の断片の `@works` は、名前空間 NS の名前としても引けるようにした（`flatten_names`）。同じ名前の `@works` が 2 つの断片にあって大きさが違うときは、大きい方を取る（`classify`）。2 つの断片が同じラベルを定義するときは、後の断片を外す（env パック、`broken_fragments`）。**
    - MSX のスプライトドライバ（`libmsx_spdrv.asm`、`; @lib MSXSPDRV`）は、ワークを `; @works sprite_page:1,…` で定義し、コードでは `MSXSPDRV.sprite_page` と書く（slangc は `@lib` の中の `@works` を名前空間の中に置く）。以前の libpack は `NS.W` を `@works` の名前と結び付けず、「定義されていない」として 10 個の断片を外していた。
    - ワークの名前は、以前どおり名前空間を付けない形のまま（`W`）にする。`NS.W` と書かれた所も、名前空間の中で `W` と書かれた所も、`W` になる。別の名前空間が自分の `W`（`EQU` など）を持っていても、そこで書かれた `NS.W` は NS のワークを指す（自分の `W` に読み替えない）。X1 の `MAGLIB`・`PSGLIB`・`SOROBANLIB` の `@works` は名前空間の中から `W` で引かれているので、こうすると `SLANGZXN.SLB`・`SLANGX1.SLB` のバイト列は変わらない。2 つの名前空間が同じ名前のワークを持つと、1 つのワークにまとまる（以前と同じ）。
    - ただし、アセンブラが見るラベルの中に同じ `W` があるとき（名前空間を外した後の名前 `NS2__K`・名前空間の外の名前・`G.L` から作られる `G__L`・断片の名前・別名・初期化の名前）は、`NS.W` を `W` に読み替えない。読み替えると、ワークの番地ではなくそのラベルの値が入る。`NS.W` は書かれたまま残り、その断片は「定義されていない」として外れる（以前と同じ）。この判定は、すべての名前を平らにした後で行う。
    - スプライトドライバの `SPDRV_WORK` と `SPDRV2_WORK` は、同じ名前のワーク（`sprite_attribute` など）を違う大きさ（128・256）で定義している。以前は先に出てきた方の大きさを黙って使っていた（`SPDRV2` が 128 バイトのワークに 256 バイト書くことになる）。大きい方を取り、警告を出す。
    - 同じ 2 つの断片は、同じ名前空間で同じ名前の `EQU`（`vram_sprite_attribute1` など）を違う値で定義している。slangc でも 1 つのプログラムに両方は入らない。libpack はライブラリ全体を 1 度にアセンブルするので、以前は（両方が外れていて表に出なかったが）アセンブルが止まっていた。後の断片を「`X` is also defined by …」として外す。重なりを見るのは、ほかの理由（定義の無い名前など）で外れる断片を除いた後で、先の断片が外れるなら後の断片は残る。

## ランタイム更新履歴

- **`b9ecaea`**: バリアント置換ペアは `__NOROM` が `PRT` と `GETC`、`__LOWRAM` が `SLANGINIT` と `SLANGINIT__NEX`（いずれも IDE 版）。`SLANGZXN.SLB` は 22,193 バイト（割り当て領域 24,576 バイト）。
- **`de605f8`（`#MODULE` 対応）**: `ZXN_MODULE` が追加（断片数 217）。`; @requires next` ディレクティブを読み飛ばすよう対応。リンカ定義シンボルに `__MODTBL`（`ZXN_MODULE` テーブル。リンカが本体コード末尾に配置）を追加。`SLANGZXN.SLB` は 22,265 バイト。
- **`ea11082`（slang #286〜#288）**: `GETC`（ROM 使用版）が `KEY_CODE` 呼び出し中のみ `IY` を 0 バイト領域へ向けるよう変更（CAPS LOCK 判定がローカル変数に依存しないようにする）。`FREAD`・`FWRITE` が読み書きバイト数を `HL` で返すように変更（IDE ラッパーの出口 `__RTEXIT` は `AF` と `HL` を保存するためそのまま返る）。断片数 217、`SLANGZXN.SLB` は 22,280 バイト。
- **`7a5c4a2`（slang #289）**: ライセンス表記のみ変更。`libfloat.asm`・`libcompress.asm` 先頭（最初の `; @name` より前）にコメント行が追加されたが、`parse_fragments` が読み飛ばすため `SLANGZXN.SLB` は `ea11082` と完全一致。
- **`ae5d8d4`（slang #304 まで）**: zxn ランタイムは変更なし（`SLANGZXN.SLB` は完全一致）。x1 は `liblsx_base.asm` の誤記修正（`sMSX`・`sMSG`・`sNL`・`sPAUSE` が `SLANGX1.SLB` へ収録）と `libx1_base.asm`・`liblsx_file.asm` の追加を実施。`STICK` の自己コード向け 8 ビット参照 `$0101 * (((L >> 8) + c) & $FF)` を、SLB 外部参照種別 6（ピース内ラベル上位バイト、加算値 = ラベル位置 + `c × 256`）× 2 として格納できるよう対応（この厳密形式のみ許可し、それ以外は従来どおり拒否）。`GRPSETUP` は `ALIGN` を含む `LINE` を呼ぶため除外。`SOROBAN`・`SOROBANWORK` も収録（項目 10）。
- **`da649ac`（slang #306、#307）**: zxn で `PRINT` 最下行スクロール・`COLOR` 反映・1 行入力（`GETL`・`GETLIN`・`LINPUT`・`INPUT`）、関数 `SPR_UPDATE`・`SPR_STATUS`・`MOUSE`・`CLS`・`BORDER`、12 断片への `@calls ZXNWORK` 追加、`GETC` の `IY` 変更中割り込み禁止を反映。断片数は 217 → 225（`ZXN_SCROLL`・`ZXN_PUTATR`・`ZXN_GETLINE` と関数 5 件）。`SLANGZXN.SLB` は 18,377 → 19,588 バイト（割り当て領域 24,576 バイト）。x1 は `SLANGINIT` が WORK ゼロクリア後にウォームブート先を退避するよう変更（#306）。`SLANGX1.SLB` はサイズ据え置きで `SLANGINIT__ORIG`（単独ビルド用スタートアップ）の内容のみ更新。
- **`f2ff84b`（slang #308）**: zxn の `GETC`（ROM 版）がキー押下の有無にかかわらず `H = 0` で返すよう修正（以前は `KEY_CODE` テーブルアドレス等の上位バイトが残り、`'a'` で `0261H` になっていた）。断片数 225、`SLANGZXN.SLB` は 19,588 → 19,591 バイト。x1 は変更なし。
- **`768821d`（slang #309）**: lsx の `FOPEN`（`liblsx_file.asm`。x1 版 IDE ランタイムでも使用）が、FCB の 14〜15 バイト目（LSX-Dodgers が「検索フォルダのクラスタ + 1」として解釈する領域。0 = カレントフォルダ）も 0 クリアするよう修正（以前は `FREAD`・`FWRITE` が書いた値 1（ルート）が残り、同一ファイル番号で別ファイルを再オープンするとルートフォルダを検索していた）。`SLANGX1.SLB` は 50,119 → 50,126 バイト。zxn は変更なし。
- **`3d10ed1`（slang #310）**: x1 の `ARKOS_BGM_STOP`・`ARKOS_BGM_PAUSE`・`ARKOS_PSG_END`（`libx1_arkos.asm`）が割り込みを禁止してプレイヤーを呼び出し、終了後に元の割り込み状態へ復帰するよう修正（各 3 → 16 バイト）。`SLANGX1.SLB` は 50,126 → 50,171 バイト。IDE 内実行では現在も `ARKOS_*` を直接呼び出せない（断片内の `ARKOS_BASE` をプログラム側関数として解決しようとするため: `manual-x1/README.md` 参照）ので IDE 動作に影響はない。zxn は変更なし。
- **`add1bfe`（slang #311）**: lsx の `INKEY(0)`（`liblsx_base.asm` の `sGETKY`。x1 版 IDE ランタイムでも使用）が、LSX-Dodgers 1.63 でも押し続けているキーを返し続けるよう修正。初回呼び出し（`GETKY_DOINIT`）でバージョン（`_DOSVER` の DE）を判定し、LSX-Dodgers のワーク `$EE92`（押しているキー）の直接読み込みを残すかどうかを決めるが、以前は 1.62c（`$0162`）でしか残さず、1.63（`$0163`）では押した 1 回しか返らなかった（下位バイトを `AND $FE` してから `$62` と比較するよう変更）。`SLANGX1.SLB` は 50,171 → 50,173 バイト。X1 版のビルドはこの修正のないランタイムで停止する（`tools/build.py` の `check_x1_runtime`）。zxn は変更なし。
- **`07d3d78`（slang #312、#313）**: 共通の `MEMSET`・`MEMCPY`（`core.asm`）が長さ 0 で何もせず、`MEMSET` が長さ 1 で 1 バイトだけ書くよう修正（以前は `LDIR` が `BC = 0` を 65,536 回と扱い、64K 書き込んでいた）。zxn に `DMA_COPY`・`DMA_FILL` と内部用の `ZXN_DMAGO` が追加（`libzxn_base.asm`、断片数 225 → 228。zxnDMA によるメモリ間の連続転送。長さ 0 と FFFFH を越える範囲では何もしない。64K のアドレスで重なり、コピー先が後ろの場合は後ろからコピー）。`SLANGZXN.SLB` は 19,591 → 19,859 バイト（DMA の 3 断片で 263、`MEMSET`・`MEMCPY` で 5）、`SLANGX1.SLB` は 50,173 → 50,178 バイト。`tools/build.py` は `DMA_COPY` の無いランタイム（サンプル `DMA.SL` が組めない）で停止する。
- **`7ca81a4`（slang #314）**: lsx・x1 のランタイムが LSX-Dodgers の作業領域を版によらずに読むよう変更。`SLANGINIT` が起動時に `(0001H)`（ウォームブートの飛び先）の上位バイトから作業領域の番地を求めて `LSXWORK` に控え（`sWORK` に `LSXWORK`・`LSXCTC` の 4 バイトを追加）、押しているキー（`+92H`）・x1 のテキストカーソル `_TXADR`（`+8EH`）・`WIDTH` の CRTC テーブルと行数（`+B0H`、`+97H`）・CTC のポート（`+8CH`）と IM 2 テーブル（`+C0H`）をそこから読む（以前は `$EE92` などの固定番地）。`INKEY(0)` の初回呼び出し（`GETKY_DOINIT`）は `_DOSVER` で LSX-Dodgers かどうか（`BC = 011DH`、MSX 版は `001DH`）だけを見て、版は見ない（以前は 1.62c・1.63 だけで押しているキーを読み、1.64 では押した 1 回しか返らなかった）。IDE 内での実行では `(0001H)` が IDE の復帰ゲートを指すため、`lib/x1_ide.asm` の `SLANGINIT` が `LSXWORK` に `EE00H`（IDE が起動時に確かめる LSX の作業領域のページ）を入れる。これにより、固定番地で書いていた IDE 版の `WIDTH` は不要になり削除した（元の `WIDTH` を使う）。`SLANGX1.SLB` は 50,178 → 50,175 バイト（ランタイムの増分を `WIDTH` の重複の削除が上回る）。X1 版のビルドは、この変更のないランタイム、および IDE が取り込む断片が `(0001H)` を読むランタイムで停止する（`tools/build.py` の `check_x1_runtime`）。zxn は変更なし。
- **`52528d1`（slang #315）**: zxn に Layer 2 に描く関数 `L2_CLS`・`L2_PSET`・`L2_POINT`・`L2_LINE`・`L2_BOX`・`L2_BFILL`・`L2_DRAWBANK` と、内部用の `L2WORK`・`L2_BEGIN`・`L2_END`・`L2_ADDR`・`L2_PUT`・`L2_ARGS`・`L2_RECT` が追加（`libzxn_base.asm` の末尾、断片数 228 → 242。既存の断片は変更なし）。呼ぶたびに NextReg 70H（解像度）・12H（表示しているバンク、`L2_DRAWBANK` が 0 のとき）・52H（MMU2）を読み、描く間だけ描く先のページを MMU2 に割り当てて割り込みを止め、戻るときに MMU2 と割り込みの状態を戻す（割り込みの状態は `LD A,I` で読み、0 と読んだらもう一度読む。NMOS の Z80 は `LD A,I` の途中で割り込みを受けると、許していても 0 と読むため）。使う関数の断片だけが入る（`L2_PSET` だけなら 272 バイト、全部で 1,076 バイト）。`SLANGZXN.SLB` は 19,859 → 22,393 バイト（容量 24,576 の残りは 2,183）、`SLANGX1.SLB` は変更なし（50,175 バイト）。`tools/build.py` は `L2_LINE` の無いランタイム（サンプル `L2DRAW.SL` が組めない）で停止する。
- **`350a159`（slang #316）**: zxn に、開いたファイルから 8K ページへ読む関数 `FREADPAGE` が追加（`libzxn_file.asm` の末尾、断片数 242 → 243。既存の断片は変更なし）。`FREAD` を呼んで（IDE の `FREAD` の差し替えがそのまま効く）WORK のバッファ `FRP_BUF`（`@works`、512 バイト）へ 512 バイトずつ読み、割り込みを止めて MMU2 に読み先のページを割り当てて `LDIR` で写し、MMU2 と割り込みの状態を戻す（ファイルの関数は MMU2 がページ 10 でなければならないため、ページへ直接は読まない）。`FREAD` が頼んだ数より短く返ったら終わり、失敗した回に読めた分は置かない。コードは 159 バイト。`tools/build.py` は `FREADPAGE` の無いランタイム（サンプル `PAGELOAD.SL` が組めない）で停止する。
- **`8b4ddaf`（slang #317）**: コンパイラのレジスタ用ワークで `_AF` が F・A・0 の 3 バイトになり（全体は 18 → 19 バイト）、`^A`（`_AF` + 1 のワード）が A だけを表すようになった（以前は上位バイトが `_CARRY` の下位バイトで、`FREAD` の失敗の後の `^A` が 6 ではなく 262 になり、`^A` への代入で `^CARRY` が壊れた）。共通の `GETREG`（`core.asm`）は 3 バイト目を 0 に書き直す（`^A` に 255 より大きい値を代入した後の `GETREG()` で上位バイトを残さない。3 バイト増え、`_AF+2` の外部参照を 1 つ持つ）。IDE のコンパイラも同じ並びに合わせた（`src/common/compiler/SYM.ASM` の `C_REGVARS`、`LINK.ASM`）。`SLANGZXN.SLB` は 22,393 → 22,677 バイト（`FREADPAGE` で 274、`GETREG` で 10。容量 24,576 の残りは 1,899）、`SLANGX1.SLB` は 50,175 → 50,185 バイト。`tools/build.py` は Next 版・X1 版とも、この `GETREG` の修正の無いランタイムで停止する。
- **`39dd8c9`（slang #318）**: zxn に PCM（波形の音）を鳴らす関数 `PCM_PLAY`・`PCM_LOOP`・`PCM_UPDATE`・`PCM_STOP` と内部用の `PCM_CORE` が追加（`libzxn_base.asm` の末尾、断片数 243 → 248）。8K ページの音（符号なし 8 ビット）を WORK の 1,024 バイトのリング `PCM_BUF`（`@works`）へ写し、zxnDMA のバーストモード・プリスケーラ・自動の再スタートで DAC（ポート FFDFH）へ送る。`PCM_UPDATE` は DMA の番地を読み（上位を 2 度読んで下位と合わせる）、送り終えた所を MMU2 を借りて（割り込みを止めて）満たす。止めるときは DMA の DISABLE・RESET の後に DAC を 80H にする。既存の断片で変わったのは `SPR_LOAD`（DMA のプログラムに RESET を 1 バイト足し、前に残ったプリスケーラで遅くならないようにした）だけ。`PCM_CORE` は 537 バイト。`SLANGZXN.SLB` は 22,677 → 23,510 バイト（容量 24,576 の残りは 1,066）。`tools/build.py` は `PCM_UPDATE` の無いランタイム（サンプル `PCM.SL` が組めない）で停止する。IDE は実行の後（`K_HW_RESET`）に DMA の RESET も送り、DAC を 80H に戻す。
- **`6505f0f`（slang #319）**: zxn の `INKEY(1)`（1 以上。`libzxn_input.asm`）にキーリピートが付いた。以前は `GETC` が 0 でなくなるまで回すだけで、キーが離されるのを待たなかったため、1 回の押し（0.1 秒ほど続く）で、続けて呼んだ `INKEY(1)` がいくつも同じキーで返っていた。新しい形では、呼んだときに何も押されていなければ次に押されたキーをすぐ返し、押されていたキーは押され続けていれば 25 フレーム後（前の `INKEY(1)` がリピートで返したのと同じキーなら 3 フレーム後）に返し、その前に離されたら次の押しを待ち、別のキーに替わればすぐ返す。フレームは、新しい断片 `ZXN_FRAMETICK`（`@resident shared`、`INKEY` の `@calls`）が画面の走査線（NextReg 1EH の bit 0 と 1FH、上位を下位の前後で 2 度読み、違えば読み直す）の戻りで数える（割り込みの状態・CPU の速度によらない。`INKEY(1)` の中にいる間だけ数える）。素の Spectrum（env `zxs`）は `libzxs.asm` の `ZXN_FRAMETICK__ZXS`（CPU の待ちで約 1 フレーム）に差し替わる（IDE は使わない）。`INKEY(0)` と `GETC` は変わらない。断片数 248 → 249。`SLANGZXN.SLB` は 23,510 → 23,739 バイト（容量 24,576 の残りは 837）。`tools/build.py` は `ZXN_FRAMETICK` の無いランタイムで停止する。
- **`113ceb1`（slang #320〜#329）**: MSX のランタイムだけが変わった（`msx2` のファイルの関数の修正と、走るときに MSX-DOS 1（FCB）と MSX-DOS 2（ハンドル）を選ぶ形、`libmsx2_base.asm` の追加とグラフィック・PSG・スプライトの収録、`msxlsx` が `msx2` と同じ部品を使う形、`msxrom` のキー入力・1 行入力、スプライトドライバの名前の整理、ROM ディスクの出力）。最後の #329 で、`msx2` のプログラムは 4000H へ写さず 0100H のまま動く形になった（割り込みの入口と BDOS の入口をページ 3 に置く。置ける大きさは約 51KB）。#326 は `slangbuild` の置き場の検査の修正。zxn・x1 のランタイムは変更なし（`SLANGZXN.SLB`・`SLANGX1.SLB` は `6505f0f` と完全一致。Next 版・X1 版のビルドの出力全体も同じ）。`liblsx_print.asm` の `PRT` が `CALL $0005` から `CALL BDOS`（`@calls LSXCALLS`）に変わったが、`liblsx_print.asm` を使う env は `lsx`・`cpm`・`msx2`・`msxlsx` で、zxn・x1 は使わない。
- **`f5cc04b`（slang #330〜#338）**: MSX と x1native のランタイムだけが変わった。MSX: MSX2 の VDP の部品 `libmsx_vdp.asm`（新規。`VDP_CLS`・`PSET`・`POINT`・`BFILL`・`LOGOP`・`WAIT`・パレット・表示ページ・縦横スクロール・`LINE`・`BOX`・`COPY`・`PUT`・`CIRCLE`。`msx2.env` の最後のライブラリ）、BSAVE 形式の画像ファイルを VRAM のページへ読む `VDP_BLOAD`（`libmsx2_file.asm`）、トリガーのボタンを読む `STRIG`（`libmsx_grp.asm`）、終了時に VDP を戻す `VDPEXITHOOK`（`libmsx2_base.asm`）、`MSXGRP.LIB` の `SP_LAST_PAT` を `VAR` に。x1native: #338 で FDC にリストア・シークの命令を書いた後の待ち（`libx1native_hufs.asm`・`libx1native_slfs.asm`。IDE の X1 版の SLB には入らない）。libpack は `ENV_FILES["msx2"]` に `libmsx_vdp.asm` を加え、`@init_code` の終わりにラベルへの条件の無い `JP` も認めるようにした（`VDPWORK` の `@init_code` は `JP VDPEXITHOOK` で終わる。slangc も IDE も各 `@init_code` を `CALL` するので、そのまま戻る）。`SLANGMSX2.SLB` は 32,251 → 39,888 バイト（ピース数 256 → 280。落ちる断片なし）、`SLANG.DAT` は 67,949 → 75,602 バイト。zxn・x1 は変更なし（Next 版・X1 版のビルドの出力全体が `113ceb1` と同じ）。`tools/build.py` は `VDP_CIRCLE`・`VDP_BLOAD` の無いランタイム（`7e19ea6` より古い）で msx の組み立てを止める。
- **`10259ca`（slang #339）**: MSX だけが変わった。`libmsx_vdp.asm` の `VDP_` の関数を使うプログラムは、始まりの `RG8SAV`（R#8 の控え）を覚え（`VDPWORK` の `@init_code`、WORK の `VDPR8` 1 バイト）、終わるとき（`VDPRESTORE`、画面のモードを戻す前）に `RG8SAV` と R#8 をその値に戻す（例 `MSX2VDP.SL` がスプライトを消した R#8 の SPD を残し、後のプログラムのスプライトが見えなかった）。`MSXGRP.LIB` の `SPMAN_UPDATE` は `SP_IDX` を範囲に入るまで引く（`IF` を `WHILE` に）。`SLANGMSX2.SLB` は 39,888 → 39,933 バイト（ピース数は 280 のまま）、`SLANG.DAT` は 75,602 → 75,647 バイト。本コンパイラで組んだ COM は、HELLO（VDP も `MSXGRP.LIB` も使わない）は同じ大きさ、`MSX2VDP.SL` は 18 バイト、`MSXSPDRV.SL`（`MSXGRP.LIB`）は 3 バイト増える。zxn・x1 は変更なし（Next 版・X1 版のビルドの出力全体が `f5cc04b` と同じ）。`tools/build.py` は `VDPR8` の無いランタイムで msx の組み立てを止める。
- **`d0a2b10`（slang #340〜#354）**: IDE が使うランタイムでは MSX だけが変わった。`libmsx2_base.asm` の `MSX2RESTORE`（`MSX2EXIT`・`MSX2ABORT` の両方が呼ぶ）が、割り込みを禁止している間に BIOS のキーバッファを空にする（`PUTPNT` F3F8H を `GETPNT` F3FAH へ写す。`KILBUF` と同じ。6 バイト）。`STICK`・`STRIG` はキーボードを直接読み、キーバッファを読み出さないので、実行中に押したキーが残り、DOS に戻った後にCOMMAND2 が読んでいた（上カーソルならコマンドの履歴をさかのぼる）。ほかは x1native・mz25 の slash 向けの追加と、slash 向けの `slangc` の変更（`slangc` 0.30.0。IDE の出力と比べる env の生成は変わらない）。`SLANGMSX2.SLB` は 39,933 → 39,939 バイト（ピース数は 280 のまま）、`SLANG.DAT` は 75,801 → 75,807 バイト。本コンパイラでコンパイルした COM は、どれも 6 バイト増える。zxn・x1 は変更なし（Next 版・X1 版のビルドの出力全体が `10259ca` と同じ）。`tools/build.py` は `MSX2RESTORE` がキーバッファを空にしないランタイムで msx のビルドを止める。

## ランタイム側の警告（SLANG 本体への報告事項）

- ワーク領域を参照しているにもかかわらず、そのワークを定義する断片を `@calls` に記載していない断片が存在する。libpack はリンクされたピースの `@works` のみからワークを配置するため、該当断片のみを使用するプログラムではワークが配置されず `0000H` を参照してしまう（`slangc` はこのケースでもワークを配置する）。
  - zxn（`da649ac` で修正済み）: `ULA_VISIBLE`・`SET_PAL`・`SET_PALALL`・`SET_PAL9`・`SET_PAL9ALL`・`TILE_INIT`・`TILE_VISIBLE`・`TILE_SETMAP`・`LAYER_PRIORITY`・`SPR_SET`・`LOCATE`・`GETLOCADR`（`ZXNWORK` のワーク）。修正前は `SPR_SET` と `SPR_SCALE` のみのプログラムが `LD (SPTMP),SP` で `0000H` へ書き込み、`0000H` から `SP` を読み出してクラッシュしていた。現在は `@calls ZXNWORK` が付与され、`tests/test_zxnprint.py` の `WorkAlone` で各関数を単独実行するテストを行っている。
  - x1: `X1_CTC_VEC`・`PSG_INIT`・`PSG_END`（`SWORK`）、`LSXFILE`・`FREADWRITE`（`FWORK`）、および `lib/x1_ide.asm` の `STOP__ORIG`（`SWORK`）。
- MSX（`msxrom`・`msxlsx`。`6505f0f`）で、libpack が直せない残り（ランタイムの側の書き方）:
  - `SPDRV_MOVE`: `LD A,low MSXSPDRV.sprite_attribute`（ワークのアドレスの下位バイト）。SLB の外部参照の種別に、ワークの下位バイトは無い（種別 5 は上位バイト）。`LD DE,sprite_attribute`／`ADD HL,DE` の形なら今の種別で足りる。
  - `SPDRV2_INITIALIZE`: `vram_sprite_attribute1`・`vram_sprite_attribute2` が `SPDRV_INITIALIZE` と同じ名前空間・同じ名前で、値が違う（上の 12）。名前を分ければ両方が入る。
  - `SPDRV2_UPDATE`: 利用者のソースが定義する `NAME_SPACE_DEFAULT.sprite_color_table` を、`!` を付けずに参照している。`!sprite_color_table` と書けば、利用者の名前（種別 3）として入る。
  - `SLANGINIT`（`msxlsx`）: 利用者の `CONST` で決まる `#IF MSXROMADR>0`。SLB は利用者のソースより先に作るので扱えない（msx2 では「必ず `4000H` へ写す」にして無くす、と slang 側と合意済み）。
- （SLANG-compiler `5b9b6ce` で修正済み）`NOTHL` にライブラリ未定義の `@calls OPEQHLDE` が記載されていた（`OPEQHL` の誤記とみられる）。現在は警告なしでパックできる。
- `NOTHL` は `OPEQHL` へフォールスルーするにもかかわらず、`@calls` に `OPEQHL` が記載されていない。
  - クロスコンパイラで `NOTHL` を使用し `OPEQHL` を使用しない場合、`NOTHL` の直後に別関数が配置されるおそれがある（コンパイラが `NOTHL` を直接呼び出すケースがあるかは未確認）。
