# 変更履歴

## 0.2.0

X1 版の初回リリースです。リポジトリとバージョン番号は共通とし、GitHub Releases の配布 ZIP を機種別に分割しました（Next 版：`SLANGIDE-0.2.0.zip`、X1 版：`SLANGIDE-X1-0.2.0.zip`）。

### X1 版（新規追加）

- X1turbo の LSX-Dodgers（1.63 / 1.62c）上で動作する SLANG IDE を追加しました。エディタ・コンパイラ・ファイラーは Next 版と共通で、実行（`ESC R`）および COM ファイル書き出し（`ESC W`）に対応します。マニュアルは X1 版 ZIP 内の `README.md`（リポジトリでは `manual-x1/README.md`、日本語）を参照してください。
- 動作要件：LSX-Dodgers 1.63 または 1.62c（起動時にバージョンを確認）、および EMM（512KB）または HDD。
- 作業領域の格納先：EMM の直接利用、`E:` RAM ディスク上の `SLANGIDE.SWP`、EMM 非搭載時の HDD 上スワップファイルに対応します。
- SLANG 標準ライブラリ（`TILELIB`・`SPRLIB`・`CHIPLIB`・`UILIB` はビルド済み形式で IDE に内蔵して高速化。`TILESPR`・`SOROBAN`・`GRAPH`・`GRAPHF` も同梱）と、サンプル 23 本（SLANG サンプル 21 本、および本 IDE 向けの `LINE.SL`・`MUSIC.SL`）を収録しました。
- `MUSIC.SL`：Arkos Tracker の楽曲と効果音を PSG で再生するサンプルを追加しました。プレイヤー `PSGAKM.BIN`（MIT）・楽曲 `BGM.AKM`・効果音 `SE.AKX` をカレントフォルダ（IDE フォルダ）から読み込みます。IDE はプログラム実行後に自動で PSG を消音します。
- SLANG ランタイムの修正：`FREAD` 後に同じファイル番号で別ファイルを開いても、カレントフォルダから正しく開くように修正しました（従来はルートディレクトリを検索していました）。
- 配布形式：LSX-Dodgers 1.63 が起動する VHD / D88 イメージ、および単体の `SLANGIDE.COM`・`SLANGIDE.DAT` ファイル。

### Next 版

- 起動時のエディタ初期内容を、`EXTEND R` ですぐ実行できる短い SLANG サンプルに変更しました。
- テキスト画面：`PRINT` の最下行スクロールに対応しました（従来は画面外に書き込んでいました）。また `COLOR(n)` による文字色変更、`CLS()`、`BORDER(n)` を追加しました。
- 1 行入力関数（`GETL`・`GETLIN`・`LINPUT`・`INPUT`）に対応し、サンプル `INPUT.SL` を追加しました。
- スプライト：`SPR_UPDATE`（属性の一括更新）と `SPR_STATUS`（衝突判定）を追加しました。16 色スプライト・親子スプライト・ボーダー領域への表示方法をマニュアルに追記し、サンプル `SPR16.SL` を同梱しました。
- `MOUSE(n)`（Kempston マウス）を追加しました。Mega Drive パッドのボタン読み取り方法をマニュアルに追記しました。
- `GETC()`（ROM 版）が上位バイトを 0 クリアして返すよう修正しました（従来は `IF GETC() == 'a'` が一致しない場合がありました）。また `SPR_SET`・`LOCATE` など 12 関数を単体使用した際のクラッシュを修正しました。
- 専用キー（カーソル・`DELETE`・`EDIT`・`BREAK`・`EXTEND`・`;` など 16 キー）に IDE 画面で対応しました。
- 言語機能（X1 版と共通のコンパイラ）：
  - グローバル定数配列 `CONST`（`CONST T = [1, 2, WORD 300];`）、ランタイムシンボル参照の `CONST`（`CONST @@@ = SOROBAN;`）、`CONST ASM` に対応しました。
  - 配列初期化子の `[ ]`・`BEGIN END` 記法、および `ARRAY X[] = {...}` による要素数の自動決定に対応しました。
  - 識別子での `@`・`^` 使用、およびランタイムシンボル位置への配列配置（`ARRAY WORD _PAR[8]:MAGIC^CX;`）に対応しました。
  - アドレス指定なしのプロトタイプ宣言 `MACHINE F(1);` と後方定義、および `MACHINE F(0):TBL+3;` に対応しました。
  - 二項演算子 `&`（`AND`）および `|`（`OR`）に対応しました。
  - `#ASM` の `ラベル.名前` 構文、および前方参照ラベルに対する `HIGH`・`LOW` 演算子に対応しました。
  - `#INCLUDE` の合計サイズ上限を約 31KB から 40,192 バイトへ拡張しました。

## 0.1.0

GitHub で公開した最初のリリースです（公開当時のリポジトリ名 `zxslang`、現 https://github.com/h-o-soft/slangide ）。IDE の動作は 0.0.1 と同一です。

- ソースコードを MIT ライセンスで公開しました。ビルド方法とテスト方法は `docs/development.md`（日本語）を参照してください。
- README にライセンスファイルの配置場所と開発者向けドキュメントへのリンクを追加しました。

## 0.0.1

初回リリース（試作版）。

- エディタ：80 桁 × 24 行、ソース上限 64KB、自動保存とセッション記録、文字列検索、行番号ジャンプ、色分け表示（行末・TAB マーク、`[EOF]`、エラーメッセージは赤）、キーリピート。
- コンパイラ：SLANG（PC 版 `slangc` の `zxn` ターゲットと同一ランタイム）、`#ASM`（Z80 / Z80N）、`FLOAT`、`#MODULE`、`#INCLUDE`、`#IF`、`CONST __NOROM`・`CONST __LOWRAM`。
- 実行（`EXTEND R`）、直前の実行画面の再表示（`EXTEND V`）、`BREAK` 中断。
- NEX ファイル書き出し（`EXTEND W`）、`//#PAGE` によるデータファイル同梱。
- ファイラー（`EXTEND L`）。
- マニュアル（`manual/`）およびサンプル 15 本。
