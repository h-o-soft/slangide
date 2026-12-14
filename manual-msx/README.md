# SLANG IDE MSX 版（コマンドラインコンパイラ）

SLANG IDE MSX 版のユーザーマニュアルです。MSX 版は、MSX-DOS 2 または Nextor のコマンドラインで `SLANG HOGE` と入力すると、`HOGE.SL` をコンパイルして `HOGE.COM` を作るコンパイラです。Next 版・X1 版と同じコンパイラを使っています。

MSX 版にはエディタがありません。ソースは MSX のエディタや PC で書き、MSX のディスク（SD カードなど）に置いてください。言語の説明は Next 版マニュアル（`manual/language.md` など。後述「言語とライブラリ」）を参照してください。

## 動作要件

- **MSX2 以降**（MSX2・MSX2+・turbo R）。
- **MSX-DOS 2 または Nextor**。MSX-DOS 1 では起動しません（`SLANG: needs MSX-DOS 2 or Nextor.`）。
- **メモリマッパー**（MSX-DOS 2 のマッパーサポートを使います）。コンパイル中、コンパイラ・ランタイムライブラリ・ソース・出力をマッパーのセグメントに置きます。`HELLO.SL` のような小さなプログラムで約 192KB、最大で 320KB のマッパーの空きを使います。使ったセグメントは終了時にすべて返します。
- TPA の上端（`0006H` の値）が `D600H` 以上であること。常駐プログラムが多いと起動しません（`SLANG: not enough memory (the TPA ends too low).`）。

動作を確認した環境は次のとおりです。

- OneChipBook（MSX2+ 相当）、Nextor 3.0.1（NEXTOR.SYS 2.13）、COMMAND2.COM 2.44、SD カード。3.58MHz と 8.06MHz。
- エミュレーターの openMSX（C-BIOS の MSX2+ と Nextor 2.1）。

## 配布 ZIP の構成

MSX 版の配布 ZIP（`SLANGIDE-MSX-<バージョン>.zip`）の中身は次のとおりです。

| ファイル | 内容 |
|---|---|
| `SLANGIDE/SLANG.COM` | コンパイラ本体 |
| `SLANGIDE/SLANG.DAT` | コンパイラとランタイムライブラリのデータ（`SLANG.COM` と同じフォルダに置く） |
| `SLANGIDE/` のそのほかのファイル | サンプル（`.SL`）、サンプルが使うライブラリ（`MSXGRP.LIB`）と絵（`PIC.SC5`）、サンプルを順に実行するバッチファイル（`DEMO.BAT`） |
| `README.md` | このマニュアル |
| `SAMPLES.md` | サンプルの説明 |
| `manual/` | Next 版マニュアル（言語の説明の参照先） |
| `CHANGES.md` | 変更履歴 |
| `THIRD_PARTY_NOTICES.md`、`LICENSE*.txt` | ライセンス |

## インストール

1. ZIP の `SLANGIDE` フォルダを、MSX のディスクにコピーします（例：`A:\SLANGIDE`）。
2. どのフォルダからでも `SLANG` を実行できるように、`PATH` にそのフォルダを足します（例：`SET PATH=A:\SLANGIDE;%PATH%`。`AUTOEXEC.BAT` に書いておくと便利です）。

`SLANG.COM` は、`SLANG.DAT` を自分と同じフォルダから読みます（COMMAND2 が環境変数 `PROGRAM` に設定するパスを使います）。2 つのファイルは必ず同じフォルダに置いてください。`SLANG.COM` だけを別のフォルダにコピーすると、`SLANG: SLANG.DAT is not beside SLANG.COM.` と表示して終了します。

まず次のように入力して、サンプルが動くことを確かめてください。

```
CD \SLANGIDE
SLANG MSX2VDP
MSX2VDP
```

`DEMO` と入力すると、5 本のサンプルを順にコンパイルして実行します（`SAMPLES.md`）。

## 使い方

```
SLANG [/M] NAME[.EXT]
```

- `NAME.SL` をコンパイルし、同じフォルダに `NAME.COM` を作ります。拡張子を省略すると `.SL` を補います。
- `/M` を付けると、マップファイル `NAME.MAP`（ラベルのアドレスの一覧）も作ります。
- 名前にはドライブとフォルダを付けられます（例：`SLANG B:\WORK\GAME`）。出力は、ソースと同じフォルダに作ります。
- 引数を付けずに実行すると、使い方を表示します。

成功すると、次のように表示します。

```
SLANG compiler
HELLO.COM: 629 bytes (0100H-0374H)
```

コンパイルエラーがあると、エラーのある行と内容を表示し、最後に `Compile failed: n error(s).` と表示します。このとき、`NAME.COM` は作りません（前からある `NAME.COM` はそのまま残ります）。

- 終了コード: 成功は 0、失敗（コンパイルエラー、引数やソースの問題、書き込みの失敗）は 1 です。COMMAND2 は 1 では何も表示しないので、バッチファイルの中でもそのまま次の行へ進みます。
- 名前は MSX-DOS の 8.3 の形（名前 8 文字・拡張子 3 文字まで）にしてください。収まらない名前は、ファイルを開く前に `SLANG: not an MSX-DOS name (8.3): NAME` と表示して終了します。MSX-DOS は 9 文字目以降を黙って切り捨てるため、そのまま使うと別のファイルを読み書きしてしまうからです。`#INCLUDE` の名前も同じです。
- 出力がソースや読み込んだファイルを上書きしないように、次の場合は書きません。
  - 拡張子が `.COM`・`.MAP` のソースは、コンパイルしません（`SLANG: the source must not be a .COM or .MAP file.`）。
  - コンパイル中に読み込んだファイル（`#INCLUDE` など）に `NAME.COM` と同じ名前の物があると、`NAME.COM` を書きません（`NAME.COM was not written: the compile read a file of that name.`）。`NAME.MAP` と同じ名前の物があると、`NAME.MAP` だけを書きません（`Warning: NAME.MAP was not written.`）。

### `#INCLUDE` の探し方

- `#INCLUDE` のファイルは、ドライブやルートからのパスを付けない場合、**ソースのあるフォルダ**から探します。入れ子の `#INCLUDE` も、ソースのあるフォルダが起点です。
- PC 版の SLANG コンパイラ（slangc）と違い、slangc の `include/` フォルダは探しません。`MSXGRP.LIB` などのライブラリは、ソースと同じフォルダにコピーしてください。
- パスの区切りの `/` は `\` として扱います。

### 途中で止める

コンパイル中に **CTRL+C** または **CTRL+STOP** を押すと、コンパイルを止めます。COMMAND2 が `*** Ctrl-C pressed`（または `*** Ctrl-STOP pressed`）と表示して、プロンプトに戻ります。

- 出力のファイルは、コンパイルが終わってから `NAME.MAP`（`/M` のとき）、`NAME.COM` の順に書き出します。まだ書き出していないファイルは、前からある物がそのまま残ります。コンパイル中のほとんどの時間はこの状態です。
- 書き出している最中に止めた場合は、書きかけのファイルを消します。このとき、前からあった同じ名前のファイルも残りません。
- どの場合も、借りたメモリはすべて返します。
- バッチファイルの中で止めると、COMMAND2 が `Terminate batch file (Y/N)?` と尋ねます。

### かかる時間

OneChipBook（3.58MHz、SD カード）での目安です。8MHz ではおよそ半分になります。

| ソース | 時間 |
|---|---|
| `HELLO.SL`（数行） | 約 10 秒 |
| 35KB のソース | 約 35 秒 |

時間の多くは、`SLANG.DAT` の読み込みと検査、ランタイムライブラリの読み込みです。

## 生成した COM

- PC 版の SLANG コンパイラの環境 `msx2` と同じランタイムを使います。プログラムは 0100H から実行され、コードと変数（WORK）は 0100H〜CFFFH に収める必要があります（収まらない場合はコンパイルエラーになります）。
- 実行時、ランタイムは TPA の上端の下にワークエリアとスタックを置きます。足りない場合は `Not enough memory` と表示して DOS に戻ります。
- 終了時（`MAIN` から戻る、`STOP`、CTRL+C などの中断）、ランタイムは画面のモード・VDP のレジスタ・PSG・割り込みを元に戻し、BIOS のキーバッファを空にします。`STICK`・`STRIG` で遊んだときに押したキーが、DOS のプロンプトに入ることはありません。
- 動作を確認したのは MSX-DOS 2 と Nextor の上です。ファイルの関数などの、DOS による違いは、SLANG-compiler の README の「msx2」の節を参照してください。

## 言語とライブラリ

- **言語**: Next 版マニュアルの `manual/language.md`（言語）、`manual/asm.md`（`#ASM` のアセンブラ）、`manual/float.md`（浮動小数点）を参照してください。型・演算子・制御文・関数・`#ASM`・`FLOAT` などの言語そのものは共通です。ただし、Next 版に合わせて書いた次の点は、MSX 版では違います。
  - アドレス: `ORG` の既定は 0100H、`WORK` の既定は A000H で、コードと変数は 0100H〜CFFFH に収めます（Next 版の 8000H〜FCFFH ではありません）。COM は 0100H から実行されるので、`ORG` は 0100H のままにしてください。
  - スタックは、実行時にランタイムが TPA の上端の下に置きます（前述「生成した COM」）。`CONST __STACKTOP`・`__RAM2MB`・`__NOROM`・`__LOWRAM` は Next 用の設定なので、MSX 版では使わないでください。
  - `#MODULE`（モジュール）と、`#ASM` の Z80N の拡張命令（`NEXTREG`・`LDIRX` など）は使えません（`Not available on this target`）。
  - 行頭の `//#PAGE` は、Next 版の IDE がページへファイルを読み込むための指定です。MSX 版ではただのコメントです。
  - MMU・ユーザーページなど、Next の機械についての説明は当てはまりません。
- **MSX の関数**: `manual/library.md` は Next 版のライブラリの説明です。文字の表示・キー入力・乱数・ファイル入出力など共通の関数もありますが、細かな動作は機種で違うことがあり、Next の機械を扱う関数（DMA・Layer 2・スプライト・タイルマップ・AY 音源・PCM など）は MSX 版にはありません。グラフィック・MSX2 の VDP（`VDP_*`）・`VDP_BLOAD`・PSG のサウンドドライバ・スプライトドライバ・`STICK`・`STRIG` などは、PC 版の SLANG コンパイラと同じです。説明は SLANG-compiler の README（https://github.com/h-o-soft/SLANG-compiler ）の「msx2」と「MSX関連ライブラリ」の節を参照してください。使い方の例はサンプル（`SAMPLES.md`）にあります。
- PC 版の SLANG コンパイラとの違い: `#INCLUDE` の探し方（前述）のほか、Next 版・X1 版と同じコンパイラなので、Next 版マニュアルに書いた違いがそのまま当てはまります。

## つまずきやすい所

- **ソースは ASCII で書いてください**: MSX のエディタや画面は、ふつう ASCII しか表示できません。UTF-8 の日本語のコメントは文字化けします。サンプルのコメントも英語にしてあります。改行は CR LF でも LF でも構いません。
- **長いファイル名**: PC で付けた 9 文字以上の名前は、MSX-DOS では切り詰められます。`SLANG` は 8.3 に収まらない名前を拒否します（前述）。PC からコピーするときは、8.3 の名前にしてください。
- **ライブラリは、ソースと同じフォルダに**: `#INCLUDE MSXGRP.LIB` は、ソースのあるフォルダから探します（前述「`#INCLUDE` の探し方」）。

## MSX 版固有のメッセージ一覧

| メッセージ | 意味・対処 |
|---|---|
| `SLANG [/M] NAME[.SL]: NAME.COM from NAME.SL (/M: NAME.MAP too).` | 使い方。引数が無い、または正しくない |
| `SLANG: not an MSX-DOS name (8.3): NAME` | 名前が 8.3 の形に収まらない（前述「使い方」） |
| `SLANG: the source must not be a .COM or .MAP file.` | ソースの拡張子が `.COM` か `.MAP` |
| `SLANG: needs MSX-DOS 2 or Nextor.` | MSX-DOS 1 などで実行した |
| `SLANG: not enough memory (the TPA ends too low).` | TPA が足りない（常駐プログラムを減らす） |
| `SLANG: no mapper support (MSX-DOS 2's).` | MSX-DOS 2 のマッパーサポートが無い |
| `SLANG: not enough memory (the mapper).` | マッパーの空きが足りない |
| `SLANG: SLANG.DAT is not beside SLANG.COM.` | `SLANG.DAT` が `SLANG.COM` と同じフォルダに無い |
| `SLANG: SLANG.DAT is damaged or not of this SLANG.COM.` | `SLANG.DAT` が壊れている、または別のバージョンの物（同じ ZIP の 2 つを置き直す） |
| `SLANG: the source is not there.` | ソースが見つからない |
| `SLANG: the source could not be read.` | ソースを読めなかった |
| `SLANG: the source is 64K or longer.` | ソースが 64KB 以上 |
| `Compile failed: n error(s).` | コンパイルエラーがあった（`NAME.COM` は作らない） |
| `ORG or WORK outside 0100H-CFFFH`、`Areas overlap or leave 0100H-CFFFH` | コードや変数が 0100H〜CFFFH に収まらない（コンパイルエラー） |
| `The arrays did not fit: WORK after the code, compiled again.` | 配列が既定の位置に収まらなかったため、WORK をコードの後ろに置いてコンパイルし直した（エラーではない） |
| `SLANG: not a COM: ORG is not 0100H.` | COM は 0100H から実行されるため、`ORG` で 0100H 以外を指定したプログラムは書き出せない |
| `SLANG: no code to write.` | 書き出すコードが無い |
| `NAME.COM was not written (error xxH).` | 書き込みに失敗した（xx は DOS のエラーコード。ディスクの空き・書き込み禁止を確かめる） |
| `NAME.COM was not written: the compile read a file of that name.` | 読み込んだファイルに `NAME.COM` と同じ名前の物がある（前述「使い方」） |
| `Warning: NAME.MAP was not written.` | `NAME.MAP` を書かなかった。読み込んだファイルに `NAME.MAP` と同じ名前の物があるか、書き込みに失敗した（ディスクの空き・書き込み禁止を確かめる）。`NAME.COM` は作る |
| `SLANG: internal error (page 2).` | 内部エラー（再現する手順を添えて報告してください） |

## ライセンス

- SLANG IDE 本体は MIT ライセンスです（ZIP 内の `LICENSE.txt`）。
- 同梱している第三者著作物（SLANG ランタイム、MSX のスプライトドライバ・PSG のサウンドドライバ、z80float、サンプル）の詳細は `THIRD_PARTY_NOTICES.md` にまとめています。ライセンス全文は `LICENSE-SLANG.txt`・`LICENSE-APACHE-2.0.txt` を参照してください。
- **`SLANG` で生成した COM ファイルを再配布する場合は、`LICENSE-SLANG.txt` と `LICENSE-APACHE-2.0.txt` を同梱してください。** 詳細は `THIRD_PARTY_NOTICES.md` を参照してください。
