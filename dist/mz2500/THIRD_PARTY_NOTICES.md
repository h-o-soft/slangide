# 第三者著作物および同梱コンポーネントのライセンス表記（MZ-2500 版）

SLANG IDE（MIT License、Copyright (c) 2026 OGINO Hiroshi、全文は `LICENSE.txt`）の MZ-2500 版配布物には、以下の第三者著作物および同梱コンポーネントが含まれています。MZ-2500 版のコンパイラ `slc` とサンプルは、issaUt さんが作成し、SLANG IDE に寄せたものです。

| コンポーネント / 著作物 | 収録箇所 | 出典・著作権表示 | ライセンス | ライセンス全文 |
|---|---|---|---|---|
| SLANG ランタイム | `slc` 内部、`slc` で生成した OBJ 内部 | SLANG-compiler（著作権表示は `LICENSE-SLANG.txt` のとおり。SLANG-compiler が取り込んだ第三者著作物の表記も同ファイルに含まれています） | MIT ほか | `LICENSE-SLANG.txt` |
| z80float（浮動小数点演算ライブラリ `libfloat`） | SLANG ランタイム内部（`FLOAT` を使用すると `slc` で生成した OBJ にもリンクされます） | z80float（https://github.com/Zeda/z80float）、Copyright 2018 Zeda A.K. Thomas。SLANG 向けの改変・追加部分を含め、ファイル全体に Apache License 2.0 が適用されます。`mul16` は Runer112 によるコードで、z80float に含まれるコンポーネントです。著作権表記は z80float の記載に従います | Apache License 2.0 | `LICENSE-APACHE-2.0.txt` |
| slash の `MZ_GUARD.INC`（IOCS を呼ぶ間の保護処理） | `slc` 内部。`#MODULE` を使って生成した OBJ 内部（モジュールのローダー）。`MZIOCS.LIB` を `#INCLUDE` して生成した OBJ 内部 | slash（https://github.com/issaUt/slash-mz2500）、Copyright (c) 2026 issaUt。v0.31 の物を使っています | MIT | `LICENSE-slash.txt` |
| サンプルのライブラリ（`MZFILE.LIB`・`MZGRAPHIC.LIB`・`MZPCG.LIB`・`MZIOCS.LIB`）とサンプル `MZPCG.SL` | `SLANG.D88`、`SLANGIDE/`（`#INCLUDE` すると、生成した OBJ にも含まれます） | slash の `SLASH_COMMON_FILE.LIB` ほか（Copyright (c) 2026 issaUt）と、SLANG-compiler の `include/mz25iocs/`・`include/slash/IOCS_CALL.LIB`・`examples/mz25slash/PCGDEMO.SL`（Copyright (c) 2022-2026 H.O SOFT / OGINO Hiroshi and contributors）を元に、issaUt さんが作成したもの。詳細は同じ場所の `NOTICE.TXT` | MIT | `NOTICE.TXT`、`LICENSE-slash.txt`、`LICENSE-SLANG.txt` |
| サンプル（上記以外の `.SL`） | `SLANG.D88`、`SLANGIDE/` | 本 IDE 向けに作成したもの（`HELLO.SL` は OGINO Hiroshi、そのほかは issaUt さん。`SAMPLES.md`） | MIT | `LICENSE.txt` |

`LICENSE-SLANG.txt` および `LICENSE-APACHE-2.0.txt` は SLANG-compiler から、`LICENSE-slash.txt` は slash から、そのまま複製して収録しています。

## `slc` で生成した OBJ を再配布する場合

`slc` で生成した OBJ には、SLANG ランタイムがリンクされます。`#MODULE` を使ったプログラムには slash の `MZ_GUARD.INC` を含むローダーが付き、モジュールのファイル（`.M00`〜`.M31`）と一緒に動きます。

- **OBJ（とモジュールのファイル）を再配布する場合は、`LICENSE-SLANG.txt`・`LICENSE-APACHE-2.0.txt`・`LICENSE-slash.txt` を同梱してください。** これにより、どのコンポーネントがリンクされたかを個別に判別する手間を省けます。
- サンプルのライブラリ（`MZFILE.LIB` など）を `#INCLUDE` したプログラムにはそのコードが含まれます。その場合は `NOTICE.TXT` も同梱してください。
- 本ソフトウェアの著作権者である OGINO Hiroshi が権利を有する部分（SLANG IDE 本体および SLANG ランタイムのうち OGINO Hiroshi による記述部分）については、再配布時の著作権表示およびライセンス添付を免除します。
- ただし、ランタイムと slash の `MZ_GUARD.INC` には第三者の著作物が含まれています（例：浮動小数点 `FLOAT` は z80float 由来で Apache License 2.0、`MZ_GUARD.INC` は issaUt さんの MIT）。第三者著作物に関する表示義務は上記の免除対象外のため、上記 3 つのライセンスファイルを同梱するのが確実です。
