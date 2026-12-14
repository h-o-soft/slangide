# テスト

## 実行方法

リポジトリのルートディレクトリで以下を実行する。

```sh
AILZ80ASM=/path/to/AILZ80ASM SLANG_HOME=/path/to/SLANG-compiler python3 -B -m unittest discover -s tests -v
```

- テスト開始時に `tools/build.py` が `build/test/` へ IDE をビルドし、続いて `tests/machine.c` を C コンパイラ（既定は `cc`、環境変数 `CC` で変更可能）で共有ライブラリへビルドする。
- ビルド出力先は環境変数 `SLANGIDE_BUILD` で変更できる。
- 必要な環境・ツール:
  - Python 3.9 以降（標準ライブラリのみ）
  - AILZ80ASM 1.0.31
  - SLANG-compiler のチェックアウト（環境変数 `SLANG_HOME`）およびその環境でビルドした `slangc`（後述）。`SLANG_HOME` が未設定の場合、テストはエラーを出して停止する
  - C コンパイラ

## テスト用エミュレータ（`tests/machine.c`）の仕様と制約

`tests/machine.c` は、ZX Spectrum Next のハードウェアおよび NextZXOS API の一部を再現した軽量なテスト用エミュレータであり、実機の NextZXOS ROM を動作させているわけではない。

### エミュレートしている機能

- MMU（NextReg `$50`〜`$57`）および NextReg の読み書き
- パレットおよびタイルマップ／ULA メモリ
- キーマトリクス（ポート `FEH`）および拡張キーレジスタ
- `IDE_BANK`（`M_P3DOS` 経由のページ確保・解放）
- `RST 08H` ファイル API（`F_OPEN`、`F_CLOSE`、`F_READ`、`F_WRITE`、`F_SEEK`、`F_UNLINK`、`F_RENAME`、`F_MKDIR`、`M_DOSVERSION` 等）。ファイルパスは一時ディレクトリへマッピングする。`C:/SLANGIDE` フォルダが存在しない状態も再現できる（`nx_slangide_folder(0)` を指定するとエラー 17 を返し、`F_MKDIR` で作成可能）
- `RST 10H`（文字出力を記録）
- フレーム割り込み（56 万 T ステート周期。`nx_frame_length(70000)` で 3.5MHz の 1 フレームにできる）
- 画面の走査線の位置（NextReg `1EH` の bit 0 が上位、`1FH` が下位）。時刻から求める（1 フレームを 311 ライン、`nx_frame_lines(264)` で 60Hz の 264 ライン）。2 つを読む間にも進むので、下位から上位への繰り上がりも起きる。`INKEY(1)` のキーリピートがフレームを数えるのに使う。
- 時刻を決めたキー入力（`nx_key_plan(開始, 終了, 文字)`）。ROM のキー読み取り（`KEY_SCAN`・`KEY_TEST`・`KEY_CODE`）の代わりを置き、`KEY_SCAN`（028EH）に入った時刻に押されているキーを返させる（代わりは、走っている途中には書き替えない）。
- zxnDMA（ポート `6BH`。Next の wiki の DMA の頁に合わせて書いた物）
  - メモリ間と、I/O ポートとの転送（`SPR_LOAD` のポート `5BH`、DAC のポート `FFDFH`）。連続モードは `ENABLE` でその場で全部送り、プリスケーラが残っていれば 1 バイトごとにその時間を使う。
  - バーストモードとプリスケーラ（875kHz ÷ プリスケーラ）では、時刻に合わせて 1 バイトずつ送り、その間も CPU は走る。自動の再スタート（WR5）。
  - 読み出し（`BBH` のマスク、`A7H`、ポート `6BH` の `IN`）。値は読んだその時の物（`A7H` で写しを取らない。読む側には悪い方の仮定）。`nx_dma_step_before_in(n)` で、n 回目の `IN` の前に DMA を 1 バイト進められる。
  - ポート `xxDFH`（DAC）へ書かれたバイトを、時刻と、DMA と `OUT` のどちらが書いたかと共にすべて記録する（`nx_dac_count`・`nx_dac_value`・`nx_dac_time`・`nx_dac_by_dma`）。音は聞けないので、PCM の試験はこの並びと時刻で見る。
- Z80N 命令 `PIXELAD`（`ED 94`、`PRT` が使用。サードパーティの Z80 コア本体には手を加えずモデル側で対応）

### ホスト呼び出し規約の自動検証

`RST 08H` および `RST 10H` が呼ばれるたびに以下の不変条件を検査し、違反があれば即座にテストを失敗させる。

- MMU0 / MMU1 が ROM にマッピングされていること
- MMU2、MMU3、MMU6、MMU7 が起動時のホストページであること
- `IY` レジスタが `5C3AH` であること

### ユーザープログラム実行・復帰テスト向けの機能

- ポート `7FFD` / `1FFD` のラッチ（`7FFD` への書き込みで Next 実機と同様に MMU6 / MMU7 も切り替わる）
- 指定 PC での割り込み注入と、周期フレーム割り込みの抑止
- NMOS の Z80 の `LD A,I` の読み違い（割り込みを許していても P/V を 0 と読む）を、次の n 回の `LD A,I` で起こす（`nx_lai_misread`）
- 「n 回目の API 呼び出しを失敗させる」故障注入フック（`nx_fail_hook`。エラー 6 と CF・半分だけ読み書きする・読んだ中身を変える・`F_READ` が半分だけ読んでからエラー 6 と CF を返す、の 4 通り）
- 実行アドレスのトレース記録（`nx_trace`）
- IDE 呼び出し（ゲートが MMU4 にある状態）ではシステム変数やラッチまで厳密に検証し、ユーザープログラムからの呼び出しでは単独 NEX と同じ条件（MMU0〜3）のみ検証する

### ROM 差し替え・実行監視・サイクル計測機能

- **ROM スタブ差し替え（`nx_rom_poke`）**: 通常は `HALT` のみ置かれている ROM 空間に一時的な代替ルーチンを配置できる（次の `nx_init` まで有効）。`test_runtime.py` や `test_editor.py` で、`GETC` が呼び出す `KEY_SCAN` / `KEY_TEST` / `KEY_CODE` をモックし、`KEY_CODE` が参照する `(IY+30H)` の CAPS LOCK フラグ等を検証する際に用いる。
- **複数ページ監視（`nx_watch_also`）**: `PRT` 監視に加え、最大 4 組の「アドレス＋物理ページ」を同時監視できる（`nx_watch` でリセット）。`#MODULE` を含む NEX ではモジュールごとに異なるページへ同一ウィンドウアドレスの `PRT` が配置されうるため、指定ページがマッピングされているときのみカウントする。
- **サイクル計測（`nx_cycles`）**: 経過 T ステート数を返す（28MHz の 1 フレームは 56 万 T ステート）。`test_draw.py` で 1 キー入力あたりの再描画コストやキーリピート間隔の計測に使用する。

### テスト用エミュレータでは検証できない領域

以下の項目はモデルでは正確に再現できないため、実 ROM を用いるエミュレータ（CSpect 等、`docs/emulator-check.md`）または実機で確認する。

- 実際の NextZXOS ROM 内部の細かい挙動
- SD カードの実効転送速度（モデルでは 1 バイトあたり 40 T ステートの固定値としており、フレーム数は実測値と異なる）
- 実際の映像出力・見え方
- 実機キーボードの物理的な打鍵感・チャタリング

## 主なテストスイート

- **カーネルテスト（`tests/test_kernel.py`、`R1`〜`R12`）**:
  - ユーザープログラムの実行と IDE 復帰・メモリ保護・セッション復元を検証する。
  - テスト用の手書きアセンブリプログラム `tests/programs/*.ASM` を `lib/zxn_ide.asm` と結合して実行する。
  - `tests/programs/STANDIN.inc` は、これらのカーネル単体テスト専用に用意した最小限のファイル API スタブである（実ランタイムのパック・リンク動作は `test_libpack.py` および `test_runtime.py` で別途検証している）。
- **ランタイムパックテスト（`tests/test_libpack.py`、`L1`〜`L5`）**:
  - `tools/libpack.py` による `zxn` ランタイム全ピースのパックとリンクを検証する（初回実行時は約 90 秒かかり、入力ハッシュ付きで `build/cache/` にキャッシュされる）。
  - 一時ディレクトリにテスト用ピースを生成し、不正形式の拒否および再配置結果の正当性を検証する。
  - `slangc` が利用可能な環境では、`HELLO` と `game_nomusic` のランタイムサイズを比較する（10% 以内）。`slangc` 不在時はスキップする。
- **コンパイラテスト（`tests/test_compiler.py`、`C1`〜`C7`、`C2b`、`C2c`、`R11`）**:
  - **テスト用デモ部品（`src/zxn/demo/DEMO.ASM`）**を起動し、デモ画面の `L` キー（`SOURCE.SL` をテキスト領域へロード）と `C` キー（コンパイルして実行）で実機コンパイラを駆動する（エディタの `EXTEND` コマンドとは別経路）。
  - `C1` は同一ソースを基準の `slangc` でもコンパイルして `RUN.BIN` として実行し、ランタイムの `PRT` に渡された出力バイト列を 1 文字ずつ比較する（`nx_watch` により `RT_LAUNCH`〜`RT_RETURN` の区間のみ記録）。
- **言語機能・`#ASM`・`FLOAT`・`#MODULE` テスト**:
  - `tests/test_language.py`（C8〜C12）、`tests/test_asm.py`（A1〜A8）、`tests/test_float.py`（F1〜F10）、`tests/test_module.py`、`tests/test_norom.py`、`tests/test_targets.py`。
- **Next のランタイム関数のテスト**:
  - `tests/test_dma.py`（`DMA_COPY`・`DMA_FILL`）、`tests/test_l2draw.py`（Layer 2 に描く関数。3 つの解像度で、ユーザーページ 30〜55 のすべてを Python で書いた Layer 2 の写しと 1 バイトずつ比べる。MMU2 と割り込みの状態の戻し、描く途中で割り込みが入らないこと、`LD A,I` の読み違い）、`tests/test_freadpage.py`（`FREADPAGE`。ユーザーページ 30〜55 のすべてを 1 バイトずつ比べる。ファイルの長さ・`FSEEK`・読みの失敗と途中まで読めてからの失敗・MMU2 と割り込みの戻し・写す間に割り込みが入らないこと・`LD A,I` の読み違い。サンプル `PAGELOAD.SL` の、画像を読み込む場合とファイルが短い・無い場合の表示）、`tests/test_pcm.py`（`PCM_PLAY`・`PCM_LOOP`・`PCM_UPDATE`・`PCM_STOP`。DAC に届いたバイトの並びと時刻で、長さ・ページの境目・速さ（28MHz と 3.5MHz）・繰り返し・止め方・おかしい引数・ほかの関数が DMA を使ったとき・DMA の番地を読む間に DMA が進むとき・MMU2 と割り込みの戻し・`LD A,I` の読み違い・止めたときに DAC を 80H に戻すことを見る。`SPR_LOAD` が DMA をリセットすること。END・BREAK の後に IDE が DMA を止めてリセットし、DAC を 80H に戻すこと。サンプル `PCM.SL` を、ROM のキー読み取りの代わりを置いて動かし、音が DAC に届くこと。サンプルの音が `tools/pcmsynth.py` の出力と同じこと）、`tests/test_inkey.py`（`INKEY`。時刻を決めたキー入力で、`INKEY(1)` が押し続けたキーを 25 フレーム後、その後は 3 フレームごとに返し、離すと止まること・1 回の短い押しで 1 回だけ返すこと（28MHz の 50Hz と、3.5MHz の 60Hz の走査線）。`INKEY(0)` が押し続けたキーを呼ぶたびに待たずに返すこと（`INKEY(1)` のリピートの後も）。キーを離す時刻が ROM の代わりの途中に来ても、代わりが書き替わらないこと）。
- **エディタ・描画・ファイラー・エクスポート・配布テスト**:
  - `tests/test_editor.py`（E1〜E6、共通部 `tests/editor_common.py`）、`tests/test_draw.py`（8KB 境界・ギャップ・CR LF 分断・EOF・横スクロール・バッファ満杯・`E_NEXTLINE` を Python の参照実装と全セル照合）、`tests/test_filer.py`、`tests/test_data.py`、`tests/test_nex.py`、`tests/test_samples.py`、`tests/test_manual.py`、`tests/test_dist.py`。
- **X1 版テスト（`tests/x1/`）**:
  - X1 用テストエミュレータ `tests/x1/x1machine.c` を用いたテスト群（`docs/x1.md` を参照）。
- **MSX のテスト（`tests/msx/`）**:
  - slangc で作った COM を openMSX＋C-BIOS＋Nextor（実機の ROM は使わない）で実行して確かめる（`tests/msx/test_msx_emu.py`、M1〜M7。M6 は DOS 2 の呼び出し、M7 はコマンドラインコンパイラ）。openMSX と `tools/msx/setup.py` で取ってくるファイルが無い場合はスキップする（`docs/msx-emulator.md` を参照）。
  - コマンドラインコンパイラ（ホスト `msx`）を、MSX-DOS 2 のテスト用エミュレータ `tests/msx/msxmachine.c` で確認する（`tests/msx/test_msx_cli.py`。`docs/msx.md` を参照）。slang の `msx2` が実行部を 0100H のまま実行する形式でない場合はスキップする。

## 基準比較用の `slangc`

クロスコンパイラとの出力比較テストは、`$SLANG_HOME/src/SLANGCompiler.CLI/bin/Release/net*/slangc`（複数ある場合は新しい .NET バージョンを自動選択、環境変数 `SLANGC` で上書き可能）を使用する。`slangc` が見つからない場合、比較系テストはスキップされる。

- **現行の基準コミット**: `SLANG-compiler` の `main` `d0a2b10`（`slangc 0.30.0`、.NET 10）。
- **ビルド方法**:
  ```sh
  git clone https://github.com/h-o-soft/SLANG-compiler
  git -C SLANG-compiler checkout d0a2b10
  dotnet build SLANG-compiler -c Release
  export SLANG_HOME=$PWD/SLANG-compiler
  ```
- `$SLANG_HOME` は同一ソースツリーから IDE 用ランタイム（`$SLANG_HOME/runtime`）、比較用 `slangc` / `slangbuild`、および参照サンプル（`$SLANG_HOME/examples/zxn`）をまとめて供給する（`#MODULE` テストでは同一ツリーの `slangbuild` も使用する）。
- 必要に応じて `DOTNET_ROOT` を設定した環境で `-E zxn` を指定して動作させる。

## サードパーティ製コード・流用元

- `tests/vendor/`: Z80 CPU エミュレータ（superzazu/z80、Nicolas Allemand、MIT）。LSX-Dodgers Next の `next/tests/vendor/` から無改変でコピーしている（SHA-256 は `tests/vendor/README.TXT` を参照）。
- `tests/machine.c`: LSX-Dodgers Next の `next/tests/machine.c`（MIT）をベースに再実装した。
- `tools/font.py`: LSX-Dodgers Next の `next/font.py`（MIT）をベースに、エディタ用の制御文字グリフ（9 番 TAB、13 番改行）を追加した。
