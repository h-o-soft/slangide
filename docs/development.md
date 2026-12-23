# SLANG IDE の開発

SLANG IDE（ZX Spectrum Next および X1 上で SLANG プログラムを編集・コンパイル・実行し、NEX や COM を生成する統合開発環境）と、同じコンパイラを使う X1・MSX・MZ-2500 のコマンドライン版をビルド・テストし、配布 ZIP を作成するための開発者向けガイドである。利用者向けドキュメントはリポジトリ最上位の `README.md`（各機種への入口ページ、手動管理）および各機種向けマニュアル（`manual/README.md`、`manual-x1/README.md`、`manual-msx/README.md`、`manual-mz2500/README.md`）を参照する。

- バージョン: `src/version.inc`（現行 0.5.0）。ライセンス: MIT（`LICENSE`、Copyright (c) 2026 OGINO Hiroshi）。
- 利用者向けドキュメント: `manual/`（`manual/README.md` 起点）。配布 ZIP 最上位に配置する `CHANGES.md`・`THIRD_PARTY_NOTICES.md` の元ファイルは `dist/`。
- 開発者向けドキュメント: `docs/`（メモリ配置は `docs/memory-map.md`、各コンポーネントの詳細は `docs/editor.md`、`docs/compiler.md` など）。

## 主な機能

- エディタ（80 桁表示、最大 64KB、自動保存・セッション記録、文字列検索）
- コンパイラ（SLANG。PC 版 `slangc` の `zxn` ターゲットと同一ランタイムを使用。`#ASM`、`FLOAT`、`#MODULE`、`#INCLUDE`、`#IF` に対応）
- プログラムを実行して IDE へ復帰（`EXTEND R`）、単独起動 NEX 書き出し（`EXTEND W`）、`//#PAGE` によるデータ読み込み、ファイラー（`EXTEND L`）
- サンプル 17 本（`samples/`）

## 必要な環境・ツール

- Python 3.9 以降（標準ライブラリのみ）
- AILZ80ASM 1.0.31（https://github.com/AILight/AILZ80ASM 。環境変数 `AILZ80ASM`、`--assembler` オプション、または `PATH` で指定）
- SLANG-compiler（https://github.com/h-o-soft/SLANG-compiler ）のチェックアウト。IDE のランタイムはその `runtime/` から生成する。現行の基準コミットは `main` の `d0a2b10`。配置先を環境変数 `SLANG_HOME` で指定する（未設定の場合、ビルドツールもテストもエラーで停止する）。

  ```sh
  git clone https://github.com/h-o-soft/SLANG-compiler
  git -C SLANG-compiler checkout d0a2b10
  export SLANG_HOME=$PWD/SLANG-compiler
  ```

  - `da649ac` より古いチェックアウト（サンプル `INPUT.SL`・`SPR16.SL` が使用する `CLS`、`SPR_UPDATE`、1 行入力が未実装のもの）では、`tools/build.py` が `the runtime is older than SLANG-compiler da649ac` で停止する。
  - 同じく `07d3d78` より古いチェックアウト（サンプル `DMA.SL` が使用する `DMA_COPY`・`DMA_FILL` が無いもの）では、`tools/build.py` が `the runtime is older than SLANG-compiler 07d3d78` で停止する。
  - 同じく `52528d1` より古いチェックアウト（サンプル `L2DRAW.SL` が使用する、Layer 2 に描く関数 `L2_CLS`・`L2_PSET`・`L2_POINT`・`L2_LINE`・`L2_BOX`・`L2_BFILL`・`L2_DRAWBANK` が無いもの）では、`tools/build.py` が `no L2_LINE: the runtime is older than SLANG-compiler 52528d1` で停止する。
  - 同じく `350a159` より古いチェックアウト（サンプル `PAGELOAD.SL` が使用する、ファイルを 8K ページへ読む関数 `FREADPAGE` が無いもの）では、`tools/build.py` が `no FREADPAGE: the runtime is older than SLANG-compiler 350a159` で停止する。
  - 同じく `39dd8c9` より古いチェックアウト（サンプル `PCM.SL` が使用する、PCM（波形の音）を鳴らす関数 `PCM_PLAY`・`PCM_LOOP`・`PCM_UPDATE`・`PCM_STOP` が無いもの）では、`tools/build.py` が `no PCM_UPDATE: the runtime is older than SLANG-compiler 39dd8c9` で停止する。
  - 同じく `6505f0f` より古いチェックアウト（`INKEY(1)` にキーリピートが無く、1 回の押しで続けて呼んだ `INKEY(1)` がいくつも返るもの。説明書がキーリピートを説明している）では、`tools/build.py` が `no ZXN_FRAMETICK: the runtime is older than SLANG-compiler 6505f0f` で停止する（`ZXN_FRAMETICK` はキーリピートがフレームを数える断片）。
  - Next 版・X1 版とも、`8b4ddaf` より古いチェックアウト（`GETREG` が `^A` の上位バイト、すなわち `_AF` の 3 バイト目を 0 に書き直さないもの）では、`tools/build.py` が `GETREG leaves the high byte of ^A: the runtime is older than SLANG-compiler 8b4ddaf` で停止する。IDE のコンパイラはレジスタ用ワークの `_AF` を `slangc` と同じく F・A・0 の 3 バイトで配置する（`^A` は A だけを表し、`^A` への代入で `^CARRY` を壊さない）ため、255 より大きい値を `^A` に代入した後の `GETREG()` で上位バイトが残らないよう、ランタイムの修正を必要とする。
  - X1 版のビルド（`--host x1`、および `tools/dist.py --host x1`）は、`768821d` より古いチェックアウト（`FOPEN` が FCB の 14〜15 バイト目を 0 クリアせず、`FREAD` 後に同一番号で別ファイルを開くとルートフォルダを参照してしまうもの）では `FOPEN leaves FCB+14-15: the runtime is older than SLANG-compiler 768821d` で停止する。
  - 同じく X1 版のビルドは、`7ca81a4` より古いチェックアウト（`INKEY(0)` が押し続けているキーを返し続けるのが、知っている版の LSX-Dodgers（1.62c・1.63）のときだけで、1.64 では押した 1 回しか返らないもの。LSX-Dodgers の作業領域を `LSXWORK` から読まないもの）では `INKEY(0) does not read a key held through LSXWORK on every LSX-Dodgers: the runtime is older than SLANG-compiler 7ca81a4` で停止する。
  - 同じく X1 版のビルドは、IDE 内で実行するプログラムが取り込む断片（IDE が差し替える `SLANGINIT`・`sGETL` を除く）が `(0001H)` を読む場合、`<断片名> reads 0001H, which is the IDE's gate while a program runs` で停止する。IDE 内での実行中、`0001H` は IDE の復帰ゲートを指すため、そこから LSX-Dodgers の作業領域を求めると誤る（`lib/x1_ide.asm`）。

- テスト実行時に追加で必要なもの:
  - 同一チェックアウトからビルドした `slangc` および `slangbuild`（`d0a2b10` は .NET 10 SDK を用い、`$SLANG_HOME` で `dotnet build -c Release` を実行する。テストは `bin/Release/net*/` の新しい方を使用する）。IDE の出力と比較する基準として用いる。環境変数 `SLANGC` で別の `slangc` を指定することもできる。
  - C コンパイラ（既定は `cc`、環境変数 `CC` で変更可能）。テスト用エミュレータ `tests/machine.c` のビルドに使用する。
- CSpect で動作確認する場合のみ: CSpect 本体と NextZXOS の SD カードイメージ（`docs/emulator-check.md`、配置先は環境変数 `ZXN`）。
- MZ-2500 版（`tools/build_mz2500.py`、`tools/dist.py --host mz2500`）をビルドする場合のみ: slash（[issaUt/slash-mz2500](https://github.com/issaUt/slash-mz2500) の v0.31、または `98c6e8b`）のチェックアウト。配置先を環境変数 `SLASH_HOME` で指定する。`src/sdk/native/MZ_GUARD.INC` だけを使う。配布 ZIP を作る場合は、さらに mzd88（[issaUt/mz2500-tools](https://github.com/issaUt/mz2500-tools) の `be756e3` 以降。`gcc -std=c11 -O2 mzd88.c -o mzd88` でビルドする）。テスト（`tests/test_dist.py`）は、`SLASH_HOME` と、mzd88 のパスを入れた環境変数 `MZD88` があるときだけ、それらを使う試験を実行する。
- MSX のテスト（`tests/msx/`）を実行する場合のみ: openMSX（Ubuntu では `sudo apt install openmsx`、または環境変数 `OPENMSX`）と、`python3 tools/msx/setup.py` で取ってくる C-BIOS＋Nextor の一式（リポジトリの外の `~/.cache/slangide/msx`。`docs/msx-emulator.md`）。無い場合、MSX のテストはスキップされる。

## ビルド

```sh
AILZ80ASM=/path/to/AILZ80ASM SLANG_HOME=/path/to/SLANG-compiler python3 tools/build.py
```

- 出力先: `build/sd/SLANGIDE/SLANGIDE.NEX`。各コンポーネントのサイズは `build/sizes.json` に記録される。
- ランタイムの参照元は既定で `$SLANG_HOME/runtime`。`--runtime` オプションまたは環境変数 `SLANG_RUNTIME` で変更できる（`docs/libpack.md`）。

## テスト

`tests/README.md` を参照。

## ソースコード構成

- `src/common/`: ホスト共通コンポーネント（`editor/`、`compiler/`）。
- `src/zxn/`: ZX Spectrum Next 専用コード。`layout.inc`（アドレスおよびページ定義）、`kernel/`、`boot/`、`demo/`、`host/`（ホスト依存の下位層。エディタのメモリウィンドウ・キー・画面は `ehost*.inc`、コンパイラのメモリウィンドウ・バンク切り替え・出力・テキスト読み込み・行アドレステーブルは `chost*.inc`、Next 専用カーネル API は `kapi_host.inc`）、`export/`（NEX 書き出しおよび `//#PAGE` データ処理）。
- `src/kapi.inc`（両ホスト共通のカーネル API 定義）と `src/version.inc` は Next / X1 双方で共用する。
- 各コンポーネントは `INCLUDE "layout.inc"` や `INCLUDE "host/..."` のようにファイル名のみで参照し、`tools/build.py` がビルド出力フォルダ、`src/zxn`、`src` の順に検索する。`host/` のインクルードファイルは元のコード位置へそのまま展開されるため、配置順を変更すると生成バイナリのバイト列が変化する。
- コンポーネント内ではメモリウィンドウ等のアドレスを即値で記述せず、`layout.inc` のシンボル（`WIN_BASE`、`WIN_HI`、`TWIN6_*`、`CDATA_BASE`、`COMP_BASE`、`OVL_BASE`）を使用する。`build.py` がこれらが 8KB 境界に揃っているかを検証する。
- ターゲット一覧は `targets/targets.json` で管理する（`docs/compiler.md` の「処理の流れ」0 番を参照）。
- X1 版: `src/x1/`（`layout.inc`、`kernel/`、`demo/`、`host/kapi_host.inc`）。`python3 tools/build.py --host x1` で `build/x1/SLANGIDE.COM` と `SLANGIDE.DAT` を生成する。テストは `tests/x1/`（X1 用テストエミュレータ `x1machine.c`）。詳細は `docs/x1.md`。
- MSX-DOS 2／Nextor 版コマンドラインコンパイラ: `src/msx/`（`layout.inc`、`kernel/`、`host/`、`compiler/CMX.ASM`）。`python3 tools/build.py --host msx` で `build/msx/SLANG.COM` と `SLANG.DAT` を生成する。slang の `msx2` が実行部を 0100H のまま実行する形式でない場合（`113ceb1` より古い）と、MSX2 の VDP の関数（`libmsx_vdp.asm`、`VDP_BLOAD`）が無い場合（`7e19ea6` より古い。`no VDP_CIRCLE: the runtime is older than SLANG-compiler 7e19ea6`）、終了時に R#8 を戻さない場合（`10259ca` より古い。`no VDPR8: the runtime is older than SLANG-compiler 10259ca`）、終了時にキーバッファを空にしない場合（`d0a2b10` より古い。`MSX2RESTORE leaves the key buffer: the runtime is older than SLANG-compiler d0a2b10`）は停止する。テストは `tests/msx/test_msx_cli.py`（MSX-DOS 2 のテスト用エミュレータ `msxmachine.c`）と `tests/msx/test_msx_emu.py` の M6〜M9。詳細は `docs/msx.md`。
- MZ-2500（slash）版コマンドラインコンパイラ `slc`（issaUt さん作）: `src/mz2500/`（`layout.inc`、`KERNEL.ASM` ほか、`host/`）。X1 のコマンドライン版のコンパイラを共有する。`SLASH_HOME=... python3 tools/build_mz2500.py` で `build/mz2500/slc` を生成する。生成対象は SLANG-compiler の `mz25slash`。PC にはテスト用の MZ-2500 エミュレータが無く、動作の確認は MZ-2500（実機・エミュレータ）で行う。`tests/mz2500_*.py` はその試験の入力を作る・結果を検査するスクリプト。詳細は `docs/mz2500.md`。

## リファクタリング時のバイナリ一致検証

ファイル配置やシンボル名の変更のみを行うリファクタリングでは、ビルド生成物および IDE がコンパイルする実行イメージが変更前とバイト単位で完全一致するはずである。これを確認するための仕組みを備えている。

- `tools/build.py` は、NEX と各コンポーネント・フォント・SLB の SHA-256 を `build/hashes.json`（`--output` 指定先）へ書き出す。
- 環境変数 `SLANGIDE_IMAGE_LOG=<ファイル>` を指定してテストを実行すると、IDE がコンパイルした実行イメージと `EXTEND W` が出力した NEX の SHA-256 を、テスト名・連番・種別とともに 1 行 1 件の JSONL 形式で追記する（未設定時は何もしない）。

```sh
python3 tools/build.py --output build/before   # 変更前
SLANGIDE_IMAGE_LOG=$PWD/build/before-images.jsonl python3 -B -m unittest discover -s tests
# 変更後も同様に取得し、hashes.json と .jsonl を diff で比較する
```

- 比較用の基準ファイルはコミットしない（`build/` 配下に置き、ファイル名に取得元のバージョン等を明記する）。
- 記録対象は、コンパイル成功時（コンパイラの `C_COMPILED`）における ORG〜ランタイム末尾および `#MODULE` コード、ならびに `EXTEND W` による NEX 書き出し完了時（エディタの `E_WRITENEX_DONE`）の NEX イメージである。いずれのラベルも機械語バイト列に影響しない。

### 記録機能のない古いバージョンと比較する手順

`hashes.json` や `SLANGIDE_IMAGE_LOG` が導入される前の古いバージョンと比較する場合は、次の手順で記録機構のみを移植してから比較する。

1. 比較対象の古いコミットから作業用ブランチを作成する。
2. 記録に必要な要素を移植する。対象は `tools/build.py` の `hashes.json` 出力処理、`tests/harness.py` と `tests/machine.c` の記録処理（`SLANGIDE_IMAGE_LOG`、`nx_log_at`）、および 2 つのラベル（コンパイラの `C_COMPILED` とエディタの `E_WRITENEX_DONE`）である。
3. `git cherry-pick` を用いる場合は、以下のコミットを古い順に適用する。
   - `545101e`（`tools/build.py` の `hashes.json`、および `tests/harness.py` の `IMAGE_LOG`・`log_image` 等）
   - `da149ce`、`ab59578`、`49506a3`、`0ddb530`、`c83858b`（記録ポイントとラベル）
   - コンフリクトが生じた箇所は、記録機構の行のみ新しい側を採用し、それ以外は古いバージョンのコードを維持する。
4. 0.1.0 以前のディレクトリ構成（`src/compiler/`・`src/editor/`）では、2 つのラベルを旧ファイル構成へ手動追加する。新しい配置のファイル（`src/zxn/export/nexout.inc` 等）は追加しない。
   - `C_COMPILED`: `src/compiler/COMP.ASM` の `CALL C_MAP` の直後
   - `E_WRITENEX_DONE`: `src/editor/EFILE.ASM` の `E_WRITENEX` 内、`CALL E_SAVEFILE_SYNC` と `JR C,E_WRITENEX_FAIL` の直後（`LD HL,E_MSG_WROTE` の直前）
5. ラベル追加後のビルド結果が追加前と `hashes.json` 上でバイト一致することを確認し、新旧双方に存在するテストの記録同士を比較する（新しく追加されたテストの記録は旧版に存在しないため除外する）。

## 配布 ZIP の作成

Next 用（既定）、X1 用（`--host x1`）、MSX 用（`--host msx`）、MZ-2500 用（`--host mz2500`）の 4 種類を生成できる。

```sh
AILZ80ASM=/path/to/AILZ80ASM SLANG_HOME=/path/to/SLANG-compiler python3 tools/dist.py
```

- 出力先: `build/dist/SLANGIDE-<バージョン>.zip` および SHA-256 一覧 `build/dist/SLANGIDE-<バージョン>.sha256`。
- 未コミットの変更がある場合はエラーで停止する（試作時のみ `--allow-dirty` を指定でき、ファイル名に `-dirty` が付与される）。
- 収録内容:
  - 最上位: `README.md`、`README.en.md`（`manual/` の同名ファイルからリンク先に `manual/` を付加して生成）、`LICENSE.txt`、`THIRD_PARTY_NOTICES.md`、`LICENSE-SLANG.txt`、`LICENSE-APACHE-2.0.txt`、`CHANGES.md`
    - `LICENSE-SLANG.txt` と `LICENSE-APACHE-2.0.txt` は `SLANG-compiler` の `LICENSE` と `LICENSE-APACHE-2.0.txt` を `dist/` へコピーしたものである。ランタイムの参照元を更新した場合はコピーし直す（`tests/test_dist.py` が `$SLANG_HOME` 側と一致するか検証する）。
  - `SLANGIDE/`（SD カードの `C:/SLANGIDE/` へコピーするファイル群）: `SLANGIDE.NEX`、サンプルプログラム、サンプルが `//#PAGE` で読み込むデータファイル、`ARKOS.TXT`
  - `manual/`: マニュアル（`.md`）と `images/` 配下のスクリーンショット
- ビルド時チェック項目（以下のいずれかに該当するとエラーで停止する）:
  - サンプルが参照するデータファイルが不足している
  - サンプル本体でもサンプル用データでもない不要なファイルが `samples/` に混入している
  - マニュアルのページ不足、リンク切れ、またはどのページからも参照されていないスクリーンショットが存在する
  - `dist/notices.txt` に記載されたライセンス・表記ファイルや、README・`THIRD_PARTY_NOTICES.md` 上の表記、Apache 2.0 全文が不足している
  - バージョン整合性（`dist/CHANGES.md` の該当セクション、NEX 起動タイトル表示）が一致しない

### X1 用配布 ZIP

```sh
AILZ80ASM=... SLANG_HOME=... python3 tools/dist.py --host x1 --ldsys ldsys_164.zip --ldhdd /path/to/ldhdd.py
```

- 外部依存ファイル（リポジトリには含めない）:
  - `ldsys_164.zip`（[tablacus/LSX-Dodgers](https://github.com/tablacus/LSX-Dodgers) 1.64 の Release。展開済みの `ldsys.d88` でも可。1.63 の `ldsys_163.zip`・1.62c の `dsys_162c.zip` は非対応）。`ldsys.d88` の SHA-256 が `tools/dist.py` の `LDSYS_SHA256` と一致しない場合は停止する。
  - LD-hdd の `ldhdd.py`（[ho-ogino/LD-hdd](https://github.com/ho-ogino/LD-hdd) の `ld-hddboot/`）。VHD イメージの生成に使用する。
- 出力先: `build/dist/SLANGIDE-X1-<バージョン>.zip` および `.sha256`。X1 用ビルド中間物は `build/dist/build-x1/`、コマンドライン版（`--host x1cli`）のビルド中間物は `build/dist/build-x1cli/` に置かれる。
- 収録内容: `README.md`（`manual-x1/README.md` をそのまま配置）、`CHANGES.md`、`THIRD_PARTY_NOTICES.md`（`dist/x1/`）、`SAMPLES.md`（`samples-x1/README.md`）、ライセンスファイル 6 種（`dist/x1/notices.txt`）、`SLANGIDE/`（IDE の COM・DAT、コマンドライン版の `SLANG.COM`・`SLANG.DAT`、`.LIB` 8 ファイル、`samples-x1/` のサンプル）、`manual/`（共通操作の参照先となる Next マニュアル）、`SLANGIDE.D88`、`SLANG.D88`、`SLANGIDE.VHD`（`docs/x1.md` の「配布」、`SLANG.D88` は `docs/x1cli.md` の「配布」を参照）。
- X1 固有のチェック項目（Next 共通項目に加えて以下を検証し、不備があれば停止する）:
  - `.LIB` が `SLANGIDE.DAT` 内のパッケージと一致しない、または DAT のバージョンが一致しない
  - システムディスクに `X1_D88_SYSTEM` が含まれていない
  - D88 イメージに `X1_D88_SAMPLES` まで収まりきらない
  - `SLANG.D88` に `X1_CLI_D88_LEFT_OUT` 以外のサンプルまで収まりきらない、または空きが `X1_CLI_D88_ROOM`（32KB）を下回る
  - `SLANG.DAT` のバージョンが一致しない
  - `ldhdd.py` の実行が失敗した
- VHD は `ldhdd.py` の実行後に `\SLANGIDE` フォルダを 4 クラスタへ拡張する（`grow_folder`。理由は `docs/x1.md` の「配布」を参照）。
- VHD は `ldhdd.py` が生成するため、同一コミットから作成しても完全に同一バイト列になるとは限らない（それ以外のファイルは再現性がある）。

### MSX 用配布 ZIP

```sh
AILZ80ASM=... SLANG_HOME=... python3 tools/dist.py --host msx
```

- 出力先: `build/dist/SLANGIDE-MSX-<バージョン>.zip` および `.sha256`。MSX 用ビルド中間物（`tools/build.py --host msx` の出力）は `build/dist/build-msx/` に置かれる。
- 収録内容: `README.md`（`manual-msx/README.md` をそのまま配置）、`SAMPLES.md`（`samples-msx/README.md`）、`CHANGES.md`、`THIRD_PARTY_NOTICES.md`（`dist/msx/`）、ライセンスファイル 3 種（`dist/msx/notices.txt`）、`SLANGIDE/`（`SLANG.COM`・`SLANG.DAT`・`samples-msx/` のサンプル・サンプルが `#INCLUDE` するライブラリ・バッチファイル・`MSX_SAMPLE_DATA` の `PIC.SC5`）、`manual/`（言語の説明の参照先となる Next マニュアル）。
- 後で MSX2+ への対応や MSX の IDE を足しても同じ ZIP に入れられるように、ZIP の名前とフォルダの名前には「MSX2」を入れない。
- MSX 固有のチェック項目（以下のいずれかに該当するとエラーで停止する）:
  - `manual-msx/README.md`・`samples-msx/README.md` にリポジトリ内へのリンクがある
  - `SLANG.DAT` のヘッダ、または `SLANG.COM` の中の版の 8 バイトが `src/version.inc` と一致しない
  - サンプルが `#INCLUDE` するファイルや `MSX_SAMPLE_DATA` が `samples-msx/` に無い、サンプルでもサンプルが読むファイルでもないファイルがある、名前が MSX-DOS の 8.3 の大文字でない、`SLANG.COM`・`SLANG.DAT` と同じ名前がある
  - `dist/msx/notices.txt` のファイルが ZIP に無い、または README・`THIRD_PARTY_NOTICES.md` に名前が無い

### MZ-2500 用配布 ZIP

```sh
AILZ80ASM=... SLANG_HOME=... python3 tools/dist.py --host mz2500 --slash /path/to/slash-mz2500 --mzd88 /path/to/mzd88
```

- 外部依存（リポジトリには含めない）:
  - slash のチェックアウト（`--slash`、省略時は環境変数 `SLASH_HOME`）。`src/sdk/native/MZ_GUARD.INC` の SHA-256 が `tools/dist.py` の `SLASH_MZ_GUARD_SHA256`（v0.31 の物。`98c6e8b` も同じ）と、`LICENSE` が `dist/LICENSE-slash.txt` と一致しない場合は、ビルドの前に停止する。
  - mzd88（`--mzd88`。mz2500-tools の `be756e3` 以降）。`--date` を受け付けない古い mzd88 では停止する。
- 出力先: `build/dist/SLANGIDE-MZ2500-<バージョン>.zip` および `.sha256`。`slc` のビルド中間物（`tools/build_mz2500.py` の出力）は `build/dist/build-mz2500/` に置かれる。
- 収録内容: `README.md`（`manual-mz2500/README.md` をそのまま配置）、`SAMPLES.md`（`samples-mz2500/README.md`）、`CHANGES.md`、`THIRD_PARTY_NOTICES.md`（`dist/mz2500/`）、ライセンスファイル 4 種（`dist/mz2500/notices.txt`。slash の LICENSE は `LICENSE-slash.txt`）、`SLANGIDE/`（`slc`・`samples-mz2500/` のサンプル・サンプルが `#INCLUDE` するライブラリ・`MZ_SAMPLE_DATA` の `NOTICE.TXT`）、`SLANG.D88`、`manual/`（言語の説明の参照先となる Next マニュアル）。
- `SLANG.D88` は mzd88 で作る 2DD の slash のデータディスク。`slc` を OBJ（ロード・実行 4000H）、ほかを BSD として、`slc` の次に名前の順に入れる。ビルド済みの OBJ は入れない。`slc` は、出力先に同じ名前のファイルがあると止まるからである。各ファイルの日時は、コミットの日時（日本時間、分まで）を `--date` で与えるので、同じコミットからは同じバイト列になる。
- `slc` は版の番号を持たない（版を上げても `slc` のバイト列は変わらない）。ZIP の名前と `CHANGES.md` が版を表す。
- MZ-2500 固有のチェック項目（以下のいずれかに該当するとエラーで停止する）:
  - `manual-mz2500/README.md`・`samples-mz2500/README.md` にリポジトリ内へのリンクがある
  - `slc` が 49,152 バイトの slash4000 の形（先頭が JP）でない
  - サンプル・ライブラリが `#INCLUDE` するファイルや `NOTICE.TXT` が `samples-mz2500/` に無い、サンプルでもサンプルが読むファイルでもないファイルがある、名前が 16 バイト以内の大文字でない
  - `dist/mz2500/notices.txt` のファイルが ZIP に無い、または README・`THIRD_PARTY_NOTICES.md` に名前が無い
  - mzd88 が失敗した、または作った D88 の一覧にファイルが無い

### バージョン更新とリリース手順

1. `src/version.inc` の `DB "n.n.n"` を更新する（起動画面のタイトルと配布 ZIP 名に反映される）。
2. `dist/CHANGES.md` に `## n.n.n` セクションを追加する。
3. リポジトリ URL（`https://github.com/h-o-soft/slangide`）は、`manual/README.md`・`manual/README.en.md` および最上位 `README.md`・`README.en.md` の「リポジトリ:」「Repository:」行に記載されている。
4. 変更をコミットしたうえで `tools/dist.py` を実行し、生成した ZIP を GitHub Release へ公開する。
- 公開後にドキュメントのみ修正する場合も必ずバージョン番号を上げる（同一バージョンの ZIP を異なる内容で再配布しない）。

### 最上位の README.md と README.en.md

- リポジトリ最上位の `README.md` と `README.en.md` は、Next・X1・MSX・MZ-2500 の 4 機種への入口ページとして手動で管理し、各機種向けマニュアル（`manual/README*.md`、`manual-x1/README.md`、`manual-msx/README.md`、`manual-mz2500/README.md`）へ誘導する。
- Next 用配布 ZIP 最上位の README は、`manual/README*.md` からリンク先に `manual/` を付加して自動生成する。
- 日本語版と英語版は常に同時に更新する。最上位 2 ファイルの構造一致およびリポジトリ内リンクの有効性は `tests/test_dist.py` が検証する。`manual/` の日英 2 ファイルは見出し構成・表の行数・コードブロック・リンク先・スクリーンショット参照先・`【URL 未定】` の件数が一致しない場合 `tools/dist.py` がエラーで停止する。その他のマニュアルページは現時点で日本語のみ提供している（英語版 README にその旨を明記）。

## サードパーティ製コード・権利表記

- 配布 ZIP に含まれるサードパーティ著作物（SLANG ランタイム、z80float、フォント、サンプルデータ、Arkos プレイヤー）は `dist/THIRD_PARTY_NOTICES.md` に記載する。
- 配布 ZIP には含まれないもの:
  - `tests/vendor/`: superzazu/z80（Nicolas Allemand、MIT）。`tests/vendor/LICENSE` を参照。
  - `tools/font.py` および `tests/machine.c` のベースコードは、LSX-Dodgers Next（MIT）から流用した。
  - ビルドに使用する AILZ80ASM は、リポジトリにも配布 ZIP にも含めない。
- NextDAW Pro（有償・第三者の製品）のファイル（プレイヤー・曲・効果音）は、リポジトリ・配布 ZIP・試験のいずれにも含めない。サンプル `NEXTDAW.SL` は、利用者が自分で置いたファイルを読む。試験（`tests/test_ndp.py`）は、プレイヤーと同じ入口の表を持ち、呼ばれた内容を記録するだけの「ふりをするプレイヤー」を試験の中でアセンブルして使う（NextDAW Pro のコードは一切使わない）。

## マニュアルの書き方

`manual/` は、ZX Spectrum Next の基礎知識を持つ利用者を想定して記述する。

- 文体はです・ます調とする。表内の短い説明は「〜する」や体言止めでもよい。
- 標準的な IT 用語（サンプル、実行、バージョン、エラー、メッセージ、ビルド、テスト、アドレス、コメント、ローカル変数、コピー、シンボルテーブル、クロック、マップ、バイアス、配布 ZIP など）を自然に使い、無理な和語言い換えを避ける。
- Next の固有機能名は原語で書く（Copper、Layer 2 など）。スプライト・タイルマップのような定着したカタカナ語はそのまま使用する。
- 表の見出しは「理由」「理由・対策」「内容」のように簡潔な表現にする（「わけ」「わけと、すること」「見せるもの」のような表現は避ける）。
- サンプル画像（`SPR.SPR` のパターン 0）のキャラクターは Positive Possum であり、「ポッサム」と表記する。
- 補足用の括弧書きは、読者が知らない可能性がある用語にのみ付ける。Z80、NEX、ULA、MMU、NextReg、Layer 2 は説明不要とする。SLANG IDE 固有の用語は初出時に 1 回だけ説明する。
- 内部の開発事情は書かず、PC 版 `slangc` との違いなど利用者に必要な情報のみを記載する。
- 記載内容はソースコード・テスト・CSpect で最新の IDE 動作と一致することを確認し、操作手順は実際にその順番でキーを押して検証する。
- 画面に表示されるメッセージは実機表記のまま `コード` 形式で書く。
- `tests/test_manual.py` は、`manual/` の全ページ（`DONE` リスト）および `manual-x1/README.md` に開発用内部語や不自然な旧表現が残っていないかを検証する。新しいマニュアルページを追加した場合は `DONE` にも追加する（未登録だとテストが失敗する）。また、マニュアル内のコードブロックのうち `MAIN()` を含み `...` による省略がないものは、`tests/test_samples.py` によって自動コンパイル検証される。

## スプライト画像の PNG 編集

`tools/sprpng.py` を使うと、`.SPR`（8 ビット、16×16、1 パターン 256 バイト）のパターンを PNG に書き出し、編集後に `.SPR` へ書き戻すことができる。

```sh
python3 tools/sprpng.py export samples/SPR.SPR 0 possum.png --scale 8
python3 tools/sprpng.py import samples/SPR.SPR 0 possum.png
```

- 色は Next スプライトの既定パレット（1 バイト RRRGGGBB）を使用する。透明色 `E3H` は PNG 上で alpha 0 として扱う。
- インポート対象の PNG は 16×16 またはその整数倍（k×k のブロック単位で単色）でなければならない。パレットに存在しない色、半透明ピクセル、ブロック内の混色がある場合は何も書き込まずにエラーで停止する（自動的に近似色へ丸めない）。
- `--snap [N]`（N は 1〜8、省略時は 2）を指定すると、各 RGB チャンネルの差が N 以内でパレット色に一致する色を対象パレット色へ吸着させてインポートできる。ペイントソフトのカラープロファイル等で色値が 1 程度ずれた場合に使用する。吸着した色とドット数は色ごとに出力される（例: `Snapped (181,109,0) -> (182,109,0) ACH: 68 dots`）。N を超えて離れた色がある場合は `--snap` 指定時でもエラー停止する。パレットの階調間隔は 36 以上あるため、吸着先が一意に決まる。

## サンプルの PCM の音

サンプル `PCM.SL` の音（`samples/BOOM.PCM`・`LASER.PCM`・`COIN.PCM`・`ENGINE.PCM`。符号なし 8 ビット・モノラル、80H が無音）は、`tools/pcmsynth.py` で合成している（外部のデータを使わない）。疑似乱数は固定の列なので、何度作っても同じバイトになる。

```sh
python3 tools/pcmsynth.py            # samples/ へ書き出す（別のフォルダも指定できる）
```
