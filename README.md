# SLANG IDE

**8 ビットパソコン実機単体で、SLANG プログラムの編集・即時実行・実行ファイル化まで完結する開発環境です。** ZX Spectrum Next と Sharp X1（X1turbo）に対応しています。MSX（MSX2 以降）向けには MSX-DOS 2／Nextor の、MZ-2500 向けには slash のコマンドラインで使うコンパイラを用意しています。

English: [README.en.md](README.en.md)

ダウンロード: [最新版の配布 ZIP（GitHub Releases）](https://github.com/h-o-soft/slangide/releases/latest)

![SLANG IDE のエディタ（Next 版）。HELLO.SL を開き、EXTEND W で NEX ファイルを書き出したところ](manual/images/editor.png)

## 概要

SLANG IDE は、実機上でそのまま動作するエディタ兼コンパイラです。PC も転送ケーブルも必要ありません。

1. エディタでプログラムを書きます。
2. ショートカット操作ひとつでコンパイルし、そのまま実行できます。
3. プログラムが終了するとエディタに戻るので、修正してすぐ再実行できます。
4. 完成したら実機用の実行ファイル（Next は NEX、X1 は COM）として書き出せます。IDE なしで単体起動でき、配布も可能です。

プログラミング言語には **SLANG** を使用します。SLANG は 1988 年に雑誌『Oh!X』で発表された S-OS 向けの構造化言語です。

## 対応機種

| 対応機種 | 動作環境（OS） | 出力形式 | 配布ファイル | マニュアル |
|---|---|---|---|---|
| ZX Spectrum Next | NextZXOS | NEX | `SLANGIDE-<バージョン>.zip` | [manual/README.md](manual/README.md) |
| X1（X1turbo） | LSX-Dodgers 1.62c 以降 | COM | `SLANGIDE-X1-<バージョン>.zip` | [manual-x1/README.md](manual-x1/README.md) |
| MSX（MSX2 以降。コマンドラインのコンパイラのみ） | MSX-DOS 2・Nextor | COM | `SLANGIDE-MSX-<バージョン>.zip` | [manual-msx/README.md](manual-msx/README.md) |
| MZ-2500（コマンドラインのコンパイラのみ） | slash v0.31 | OBJ（slash のプログラム） | `SLANGIDE-MZ2500-<バージョン>.zip` | [manual-mz2500/README.md](manual-mz2500/README.md) |

エディタ・コンパイラ・ファイラーの操作方法および SLANG の言語仕様は Next 版と X1 版で共通です。MSX 版にはエディタがなく、MSX-DOS 2／Nextor のコマンドラインで `SLANG HOGE` と入力して `HOGE.SL` から `HOGE.COM` を作ります。MZ-2500 版（issaUt さん作）も同じく、slash のシェルで `./slc HOGE.SL` と入力して `HOGE.OBJ` を作ります（コンパイラと言語仕様は共通）。機種固有の詳細は各マニュアルを参照してください。主な違いは次のとおりです。

- **コマンドキー**: Next 版は `EXTEND` + 文字キー（例：`EXTEND R` で実行）、X1 版は `ESC` + 文字キー（例：`ESC R` で実行）。
- **動作要件**:
  - Next 版: ZX Spectrum Next（コア 3.1.10 以上、NextZXOS 2.08 以上）と書き込み可能な SD カード。
  - X1 版: X1turbo、LSX-Dodgers 1.62c 以降（配布物は 1.64）、EMM（512KB）または HDD（EMM が 320KB などで小さいときも HDD で動く）。エディタを持たないコマンドライン版のコンパイラ `SLANG.COM` は、EMM 312KB 以上（純正の 320KB でよい）で、FD だけでも動く。
  - MSX 版: MSX2 以降、MSX-DOS 2 または Nextor、メモリマッパー 512KB 以上。
  - MZ-2500 版: MZ-2500、slash v0.31（推奨）、書き込めるフロッピーディスク。EMM は `-ve` を使うときだけ必要。
- **ライブラリ**: Next 版は Next 固有機能（スプライト、タイルマップ、Layer 2、AY サウンド、PCM、DMA など）向けの関数を内蔵しています。X1 版は X1 の画面（テキスト・PCG・グラフィック）やサウンドを扱う関数およびライブラリ（`.LIB`）を同梱しています。MSX 版は PC 版の SLANG コンパイラの環境 `msx2` と同じ関数（MSX2 の VDP、PSG、スプライトドライバなど）を使えます。MZ-2500 版は文字の表示とキー入力の関数を内蔵し、ファイル・グラフィック・PCG はサンプルのライブラリ（`.LIB`）を使います。
- **マニュアル**: Next 版は日本語と英語、X1 版・MSX 版・MZ-2500 版は日本語のみです。

## X1 版と LSX-Dodgers について

- X1 版は **LSX-Dodgers 1.62c 以降** に対応しています。LSX-Dodgers 内部の固定アドレスや内部挙動に依存しており、1.62c・1.63・1.64 ではその位置が共通であることを確認しています。
- 起動時に LSX-Dodgers のバージョンと内部の作業領域の位置を確認し、X1 用の 1.62 以降でない場合や、作業領域の位置が異なる場合は `SLANGIDE: needs LSX-Dodgers 1.62c or later for the X1.` と表示して何も変更せず LSX-Dodgers に戻ります。
  - LSX-Dodgers から取得できるバージョン情報は「1.62」「1.63」のような形で、1.62c かどうかといった細かな差異は判別できません。1.62 系を使用する場合は必ず 1.62c を使用してください。
- X1 版の配布 ZIP には 4 種類の形式を同梱しています。
  - **VHD**（`SLANGIDE.VHD`）: LSX-Dodgers 1.64 が起動する HDD イメージに、IDE・コマンドライン版・サンプル・ライブラリをすべて収録したもの。
  - **D88**（`SLANGIDE.D88`）: LSX-Dodgers 1.64 の起動ディスク（2D）に、IDE・ライブラリ・一部のサンプルを収録したもの。
  - **D88**（`SLANG.D88`）: LSX-Dodgers 1.64 の起動ディスク（2D）に、コマンドライン版・ライブラリ・ほぼ全部のサンプルを収録したもの（IDE は入っていません。320KB の EMM と FD の X1 向け）。
  - **個別ファイル**（`SLANGIDE` フォルダ）: お手持ちの LSX-Dodgers 1.63 以降のディスクへコピーして使うためのファイル群（1.62c ではディレクトリ拡張時の LSX-Dodgers 側の不具合に遭遇する場合があるため、VHD または D88 を使用してください）。
- VHD および D88 に収録している LSX-Dodgers は、[tablacus/LSX-Dodgers](https://github.com/tablacus/LSX-Dodgers) の 1.64 です（MIT ライセンス）。

## ライセンス

- SLANG IDE 本体は MIT ライセンスです（リポジトリでは `LICENSE`、配布 ZIP では `LICENSE.txt`）。
- 同梱している第三者著作物（サードパーティ製ソフトウェアやライブラリ）の一覧とライセンス表記は、各配布 ZIP 内の `THIRD_PARTY_NOTICES.md`（リポジトリでは `dist/` 配下）にまとめています。
- IDE やコマンドライン版で生成した NEX や COM ファイルを再配布する場合は、配布 ZIP 内の `LICENSE-SLANG.txt` と `LICENSE-APACHE-2.0.txt` を同梱してください。X1 版で `GRAPH.LIB` や `GRAPHF.LIB` を使用した COM ファイルには、`LICENSE-GRAPH_LIB.txt` も同梱してください。MZ-2500 版で作った OBJ には、`LICENSE-slash.txt` も同梱してください（詳細は各機種のマニュアルを参照）。

## 連絡先・ダウンロード

- 不具合報告や質問は GitHub の Issue までお願いします。
- 最新版の配布 ZIP は [GitHub Releases](https://github.com/h-o-soft/slangide/releases/latest) で公開しています（Next 版・X1 版・MSX 版・MZ-2500 版の 4 種類）。
- 変更履歴: [dist/CHANGES.md](dist/CHANGES.md)
- リポジトリ: https://github.com/h-o-soft/slangide
- ビルド方法・テスト方法（開発者向け）: [docs/development.md](docs/development.md)
