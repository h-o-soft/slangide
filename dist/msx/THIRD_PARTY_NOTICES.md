# 第三者著作物および同梱コンポーネントのライセンス表記（MSX 版）

SLANG IDE（MIT License、Copyright (c) 2026 OGINO Hiroshi、全文は `LICENSE.txt`）の MSX 版配布物には、以下の第三者著作物および同梱コンポーネントが含まれています。

| コンポーネント / 著作物 | 収録箇所 | 出典・著作権表示 | ライセンス | ライセンス全文 |
|---|---|---|---|---|
| SLANG ランタイム | `SLANG.DAT` 内部（`SLANGMSX2.SLB`）、`SLANG` で生成した COM 内部 | SLANG-compiler（著作権表示は `LICENSE-SLANG.txt` のとおり。SLANG-compiler が取り込んだ第三者著作物の表記も同ファイルに含まれています） | MIT ほか | `LICENSE-SLANG.txt` |
| MSX のスプライトドライバ（`libmsx_spdrv`）、PSG のサウンドドライバ（`libmsx_psg`。PSGSoundDriver for MSX）、圧縮データの展開（`libcompress`。LZE・LZEe） | SLANG ランタイム内部（使用すると `SLANG` で生成した COM にもリンクされます） | SLANG ランタイムに含まれる第三者著作物です。MSX sprite driver は Copyright (c) 2023 t.hara（https://github.com/hra1129/msx_documents/tree/main/vdp/sprite_sample）、PSGSoundDriver for MSX は Copyright (c) 2021 aburi6800（https://github.com/aburi6800/msx-PSGSoundDriver）、LZE は Copyright (C)1995,2008 GORRY、LZEe の展開ルーチンは Copyright (c) 2019-2020 uniabis（https://github.com/uniabis/lzee） | MIT（LZE・LZEe は zlib ライセンスまたは LZE のライセンス） | `LICENSE-SLANG.txt` |
| z80float（浮動小数点演算ライブラリ `libfloat`） | SLANG ランタイム内部（`FLOAT` を使用すると `SLANG` で生成した COM にもリンクされます） | z80float（https://github.com/Zeda/z80float）、Copyright 2018 Zeda A.K. Thomas。SLANG 向けの改変・追加部分を含め、ファイル全体に Apache License 2.0 が適用されます。`mul16` は Runer112 によるコードで、z80float に含まれるコンポーネントです。著作権表記は z80float の記載に従います | Apache License 2.0 | `LICENSE-APACHE-2.0.txt` |
| サンプル（`MSX2VDP.SL`・`MSX2PIC.SL`・`MSXSPDRV.SL`・`MSXSPDR2.SL`）とライブラリ（`MSXGRP.LIB`） | `SLANGIDE/` | SLANG-compiler の `examples/`・`include/` からコピーしてコメントを英語にしたもの（`SAMPLES.md`） | MIT | `LICENSE-SLANG.txt` |
| サンプル（`MSX2SND.SL`・`DEMO.BAT`）と絵のデータ（`PIC.SC5`） | `SLANGIDE/` | 本 IDE 向けに OGINO Hiroshi が作成したもの | MIT | `LICENSE.txt` |

`LICENSE-SLANG.txt` および `LICENSE-APACHE-2.0.txt` は、SLANG-compiler からそのまま複製して収録しています。

## `SLANG` で生成した COM ファイルを再配布する場合

`SLANG` で生成した COM ファイルには、SLANG ランタイムがリンクされます。

- **COM ファイルを再配布する場合は、`LICENSE-SLANG.txt` と `LICENSE-APACHE-2.0.txt` を同梱してください。** これにより、どのコンポーネントがリンクされたかを個別に判別する手間を省けます。
- `MSXGRP.LIB` を `#INCLUDE` した COM ファイルにはそのコードが含まれますが、これも SLANG-compiler 由来で、`LICENSE-SLANG.txt` に含まれます。
- 本ソフトウェアの著作権者である OGINO Hiroshi が権利を有する部分（SLANG IDE 本体および SLANG ランタイムのうち OGINO Hiroshi による記述部分）については、再配布時の著作権表示およびライセンス添付を免除します。
- ただし、ランタイムには第三者の著作物も含まれています（例：浮動小数点 `FLOAT` は z80float 由来で Apache License 2.0、スプライトドライバ・PSG のサウンドドライバは上の表のとおり）。第三者著作物に関する表示義務は上記の免除対象外のため、上記 2 つのライセンスファイルを同梱するのが確実です。
