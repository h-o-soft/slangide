# MSX のサンプル（コマンドライン版 SLANG）

MSX-DOS 2 か Nextor の上で、コマンドライン版の SLANG（`SLANG.COM`・`SLANG.DAT`）でコンパイルして動かすサンプルです。使い方は MSX 版のマニュアル（配布 ZIP の `README.md`）を参照してください。MSX2 以降（V9938・V9958）で動きます。

| ファイル | 中身 | 終わり方 |
|---|---|---|
| `MSX2VDP.SL` | SCREEN 5 に、VDP のコマンドで枠・放射の線・透明つきでコピーした模様を描き、縦にスクロールする | キーを押す |
| `MSX2PIC.SL` と `PIC.SC5` | 絵のファイル `PIC.SC5` を `VDP_BLOAD` で SCREEN 5 に表示する | キーを押す |
| `MSXSPDRV.SL` と `MSXGRP.LIB` | スプライトドライバで、スプライトを並べ、自機をカーソルキー（またはジョイスティック）で動かす | スペース |
| `MSX2SND.SL` | PSG のドライバで音階を繰り返し鳴らし、スペースで効果音を重ねる | リターン |
| `MSXSPDR2.SL` と `MSXGRP.LIB` | SCREEN 5 のスプライトドライバ（`SPDRV2_`）で、2 枚重ねて色を増やしたスプライトを並べ、自機をカーソルキー（またはジョイスティック）で動かす。色はプログラムの `#ASM` の表 `sprite_color_table` から取る | スペース |
| `DEMO.BAT` | 5 つを順にコンパイルして実行する（`MSXSPDRV`・`MSX2SND`・`MSX2PIC`・`MSX2VDP`・`MSXSPDR2` の順。最後に `DEMO DONE`） | |

```
SLANG MSX2VDP
MSX2VDP
```

- `SLANG.COM`・`SLANG.DAT` は、このフォルダか、`PATH` の通ったフォルダに置きます。
- `MSX2VDP.SL`・`MSX2PIC.SL`・`MSXSPDRV.SL`・`MSXSPDR2.SL`・`MSXGRP.LIB` は、SLANG-compiler（`d0a2b10`）の `examples/`・`include/` のコピーです。元のファイルとの違いは次の 4 つです。
  - **コメントを英語に書き換えました。** MSX のエディタはふつう ASCII しか表示できず、元のコメントの日本語（UTF-8）は文字化けするためです。コードは 1 バイトも変えていません（`MSXSPDRV.SL`・`MSXSPDR2.SL` に足した 1 行を除く）。
  - `MSXGRP.LIB` の 3 つのコメントは、訳すときにコードの動きに合わせて直しました。`SETGRP` の画面は GRAPHIC2（元は GRAPHIC1）、`SPMAN_SPRITE_FLUSH` は描く予約の数を 0 に戻すだけで表示中のスプライトは消さない（元は「非表示」）、`WAIT_VSYNC` は JIFFY が最後に 0 になってから `CNT` に達するまで待つ（元は「指定フレーム待つ」）、の 3 つです。
  - 改行を CR LF にしました。
  - `MSXSPDRV.SL`・`MSXSPDR2.SL` には、スペースで終わる 1 行を足しました。元の例は終わりません。
- `MSXSPDR2.SL` の元の名前は `MSXSPDRV2.SL` です。MSX-DOS はファイル名の 9 文字目からを切り捨てるので、元の名前のままでは `MSXSPDRV.SL` と同じ名前になってしまいます。そのため名前を変えています。
- `MSX2SND.SL`（コメントは英語）と `DEMO.BAT` は、この IDE 用に書いたものです。
- 元のファイル（SLANG-compiler `d0a2b10`）:

  | コピー | 元のファイル | 元の SHA-256 |
  |---|---|---|
  | `MSX2VDP.SL` | `examples/MSX2VDP.SL` | `13c14cb60e21a51b9ee283373ab658d91b2268ffc763db57b0749d97af72532c` |
  | `MSX2PIC.SL` | `examples/MSX2PIC.SL` | `eaf871b12c07f96c0bdecbebffcea36a6ac0ba91935525a8b7a80d56be5ca8a3` |
  | `MSXSPDRV.SL` | `examples/MSXSPDRV.SL` | `664633a2ba0d54a874e65163ff34c3795c06897287605339f048300114d73da1` |
  | `MSXSPDR2.SL` | `examples/MSXSPDRV2.SL` | `57421870de323dee4da1b7c961328ef14bada445bbc1a37dd2c5780ccbef1153` |
  | `MSXGRP.LIB` | `include/MSXGRP.LIB` | `6c9f18645dcbdbb09224e209e7c0fd195d8f5402bd49fe7cd5f87f551fe52916` |
- `MSXGRP.LIB` は、`#INCLUDE` するソースと同じフォルダに置いてください。
- `MSX2VDP` はスプライトを消して（VDP の R#8 の SPD）描きます。終わるとき、ランタイムが R#8 を始まりの値に戻すので（SLANG-compiler `10259ca` から）、後に実行したプログラムのスプライトも見えます。
- `STICK`・`STRIG` はキーボードを直接読みます（`MSXSPDRV`・`MSXSPDR2`・`MSX2SND` のスペース）。そのあいだに押したキーも BIOS のキーバッファにたまりますが、終わるときにランタイムがキーバッファを空にするので（SLANG-compiler `d0a2b10` から）、DOS に戻った後のプロンプトに入りません（以前は、カーソルキーで COMMAND2 がコマンドの履歴をさかのぼりました）。
- `PIC.SC5` は `tools/msx/make_pic.py` で作った試験用の模様です。BASIC の SCREEN 5 で `BSAVE "PIC.SC5",&H0,&H69FF,S` と保存した絵（256×212、16 色）に置き換えれば、そのまま表示できます。色は MSX2 の初期パレットで表示します。ファイル内のパレットは読み込みません。色 0 は透明になり、周りの枠の色が見えます。
- テスト: リポジトリの `tests/msx/test_msx_samples.py` が、`.SL`・`.LIB`・`.BAT` が ASCII と CR LF だけであること、コピーのコメントを取り除いた中身が元のファイルのものと同じであること、それぞれがコンパイルできること、openMSX の上で `DEMO.BAT` が最後まで動くこと、`MSXSPDRV` の中で押したカーソルキーが DOS のプロンプトに入らないことを確かめます。
