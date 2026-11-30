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
- フレーム割り込み（56 万 T ステート周期）
- Z80N 命令 `PIXELAD`（`ED 94`、`PRT` が使用。サードパーティの Z80 コア本体には手を加えずモデル側で対応）

### ホスト呼び出し規約の自動検証

`RST 08H` および `RST 10H` が呼ばれるたびに以下の不変条件を検査し、違反があれば即座にテストを失敗させる。

- MMU0 / MMU1 が ROM にマッピングされていること
- MMU2、MMU3、MMU6、MMU7 が起動時のホストページであること
- `IY` レジスタが `5C3AH` であること

### ユーザープログラム実行・復帰テスト向けの機能

- ポート `7FFD` / `1FFD` のラッチ（`7FFD` への書き込みで Next 実機と同様に MMU6 / MMU7 も切り替わる）
- 指定 PC での割り込み注入と、周期フレーム割り込みの抑止
- 「n 回目の API 呼び出しを失敗させる」故障注入フック（`nx_fail_hook`）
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
- **エディタ・描画・ファイラー・エクスポート・配布テスト**:
  - `tests/test_editor.py`（E1〜E6、共通部 `tests/editor_common.py`）、`tests/test_draw.py`（8KB 境界・ギャップ・CR LF 分断・EOF・横スクロール・バッファ満杯・`E_NEXTLINE` を Python の参照実装と全セル照合）、`tests/test_filer.py`、`tests/test_data.py`、`tests/test_nex.py`、`tests/test_samples.py`、`tests/test_manual.py`、`tests/test_dist.py`。
- **X1 版テスト（`tests/x1/`）**:
  - X1 用テストエミュレータ `tests/x1/x1machine.c` を用いたテスト群（`docs/x1.md` を参照）。

## 基準比較用の `slangc`

クロスコンパイラとの出力比較テストは、`$SLANG_HOME/src/SLANGCompiler.CLI/bin/Release/net*/slangc`（複数ある場合は新しい .NET バージョンを自動選択、環境変数 `SLANGC` で上書き可能）を使用する。`slangc` が見つからない場合、比較系テストはスキップされる。

- **現行の基準コミット**: `SLANG-compiler` の `main` `add1bfe`（`slangc 0.29.0`、.NET 10）。
- **ビルド方法**:
  ```sh
  git clone https://github.com/h-o-soft/SLANG-compiler
  git -C SLANG-compiler checkout add1bfe
  dotnet build SLANG-compiler -c Release
  export SLANG_HOME=$PWD/SLANG-compiler
  ```
- `$SLANG_HOME` は同一ソースツリーから IDE 用ランタイム（`$SLANG_HOME/runtime`）、比較用 `slangc` / `slangbuild`、および参照サンプル（`$SLANG_HOME/examples/zxn`）をまとめて供給する（`#MODULE` テストでは同一ツリーの `slangbuild` も使用する）。
- 必要に応じて `DOTNET_ROOT` を設定した環境で `-E zxn` を指定して動作させる。

## サードパーティ製コード・流用元

- `tests/vendor/`: Z80 CPU エミュレータ（superzazu/z80、Nicolas Allemand、MIT）。LSX-Dodgers Next の `next/tests/vendor/` から無改変でコピーしている（SHA-256 は `tests/vendor/README.TXT` を参照）。
- `tests/machine.c`: LSX-Dodgers Next の `next/tests/machine.c`（MIT）をベースに再実装した。
- `tools/font.py`: LSX-Dodgers Next の `next/font.py`（MIT）をベースに、エディタ用の制御文字グリフ（9 番 TAB、13 番改行）を追加した。
