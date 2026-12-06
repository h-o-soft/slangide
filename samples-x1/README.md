# X1 版サンプル

X1 版 SLANG IDE で使用するサンプルプログラムです。

- PC 版 SLANG コンパイラのリポジトリ（コミット **ae5d8d4**、2026-11-21）の `examples/` に収録されているサンプルのコピーです。X1 実機での動作確認に使用したものと同じバージョンです。
- **変更しているのは、コメントと、下に書いた 3 本のコードだけ**です。日本語コメントを英語に書き換えています。X1 版 IDE の画面は 1 バイト文字（ASCII と半角カナ）しか表示できず、UTF-8 や Shift_JIS の日本語は文字化けするためです。
- 次の 3 本は、コードも変えています。実機の X1 では、電源を入れたときの PCG の中身が決まっていないためです（エミュレーターでは黒くなるので、変えなくても見た目は変わりません。X1 版の説明書の「つまずきやすい所」を参照してください）。変えた所はすべて `tests/x1/test_x1_samples.py` に書いてあり、それを元に戻すと元のファイルと同じになることをテストで確かめています。
  - `STARS_X1.SL`: PCG の空白を定義する。左上の星の数を読めるように、0 行目（いちばん上の行）を PCG の属性から外し、星が 0 行目に来ないようにする。
  - `TILETEST.SL`・`TILSPR.SL`: `TILE_INIT()` の前に `$20` を空白として定義する。
- 改行コードは CR+LF です（`.gitattributes` により Git が変換しない設定になっています）。
- ファイル名は LSX-Dodgers の 8.3 形式に合わせて大文字にし、8 文字を超えるものは短縮しています。
- `#INCLUDE` で読み込むライブラリ（`TILELIB.LIB`・`SPRLIB.LIB`・`TILESPR.LIB`・`UILIB.LIB`・`CHIPLIB.LIB`・`GRAPHF.LIB`・`SOROBAN.LIB`）は、このフォルダには含めていません。配布パッケージでは、IDE に対応するファイルを `SLANGIDE` フォルダに同梱しています（SLANG リポジトリの `include/` にあるファイルで、`SLANGIDE.DAT` 内のプリビルド済みライブラリと内容が一致することを配布ビルド時に検証しています。プリビルド済みライブラリは内容が一致する場合に使用されます）。これらのライブラリ内の日本語コメントはそのまま残っています。
- `LINE.SL` は、この IDE 用に追加した小さなサンプルです（SLANG 本体のサンプルではありません）。
- `MUSIC.SL` も、この IDE 用に追加したサンプルです（Next 版の `MUSIC.SL` を X1 向けに移植したもので、SLANG 本体のサンプルではありません）。Arkos Tracker の BGM と効果音を PSG で再生します（`1`/`2`/`3` で効果音、`P` で一時停止・再開、`SPACE` で終了）。実行時に同じフォルダから以下のファイルを読み込みます。
  - `PSGAKM.BIN`: Arkos Tracker の AKM プレイヤーです。SLANG リポジトリの **f2ff84b** にある `runtime/x1/playerAkm_x1_wrapper.asm` を、RASM 3.3.2 で `rasm playerAkm_x1_wrapper.asm -o PSGAKM_8000 -DDRIVER_ORG=0x8000` としてアセンブルしたものです（2,301 バイト）。MIT ライセンスで、全文は `ARKOS.TXT` に収録しています。
  - `BGM.AKM`・`SE.AKX`: BGM と効果音のデータです（SLANG の `examples/X1_ARKOS/` 由来で、Next 版サンプルと同一ファイルです）。
  - `ARKOS.TXT`: プレイヤーのライセンス文書です（Next 版サンプルと同一ファイルです）。
- `SLTYPE.SL`・`SLCOPY.SL` は LSX-Dodgers のコマンドライン引数でファイル名を受け取るため、`ESC W` で `.COM` ファイルを作成して LSX-Dodgers から実行してください（`ESC R` では引数を渡せません）。`SLCOPY` の出力先にはコピー元とは別の新しいファイル名を指定してください（出力先の作成時に同名の既存ファイルは空になります。サンプル先頭のコメントにも記載しています）。
- `CPMIOTST.SL` はカレントフォルダに `TEST.DAT`・`AAA.DAT`・`BBB.DAT` を作成します（同名のファイルがあると上書きされます）。これらのファイルが存在しないフォルダで実行してください（サンプル先頭のコメントにも記載しています）。X1（LSX-Dodgers）ではファイルをバイト単位で読み書きするため、2 回の `FREAD` はいずれも 200 を返します（コメントにある 256・128 は CP/M 環境での値です）。
- 元のファイルにない追記コメント: `CPMIOTST.SL`・`SLCOPY.SL`・`SLTYPE.SL` 先頭の実行上の注意、`CPMIOTST.SL` の X1 での戻り値、`FMANDEL.SL`・`MANDEL.SL`・`MAGICSMP.SL`・`STARS_X1.SL`・`STRINGS.SL`・`UITEST.SL` の概要・操作説明などです。

| ファイル名 | SLANG の `examples/` | 元の SHA-256 |
|---|---|---|
| X1CGROM.SL | X1CGROM.SL | d25c7a1f26388c9176a12c4377f71e1d75c3418977b2f916969f139fa73a21fa |
| FMANDEL.SL | FMANDEL.SL | 9d2df6c4443a25d27ba426eaf71be67bc7e40381c293387f3b41662a532bdd58 |
| SLTYPE.SL | sltype.sl | 42537907b60baaed3ac3a1c5a243060abf5d1bcb0222982b059b945baefaa9de |
| STARS_X1.SL | STARS_X1.SL | 25020c62e7e145041a1d1e48b6b0e9b024067c4fe5a55e977b6ddbfba02d5875 |
| X1GRP.SL | X1GRP.SL | dba6528ec3e92dff522c6d27d8855d733c630289cc0ca6df82dc179518a41c51 |
| CPMIOTST.SL | CPMIOTEST.SL | ecd7bf4d79ff02169e7b1c89a6714445f38973823a5ab90fb644dd73b44d6db5 |
| SPRTEST.SL | spr/SPRTEST.SL | afff25b09e37623e88bc61945139fe5396b187a8f745b395d019dfa88e0e6681 |
| SPRTEST2.SL | spr/SPRTEST2.SL | 1292ec49e3d5beb82ba4c31f09ecd316cb1151c7cf48f78ddd503a2bebd444be |
| SPRTEST3.SL | spr/SPRTEST3.SL | 648da9e83351613f201a975c65fce718acbbbd124abb6f3b8158382801805864 |
| UITEST.SL | ui/UITEST.SL | 840bea97fc100fc97f84d19a09fe96345fc8452a53d3ba9cb34f1e9d3b89c844 |
| STRINGS.SL | ui/strings.sl（UITEST.SL からインクルードするデータファイル。単体では実行不可） | 3dd0afd155bec663c0c4b08f6f97691328d7a70f8e36b9776f6f529b6822e105 |
| SCREEN.SL | x1pen/SCREEN.SL | c9ed5adca892cfd7d5d6e2fd6b05786a2d0cc4cae3fe9eef208adc6f00bf5b64 |
| SOUND.SL | x1pen/SOUND.SL | e4790c6c41e47a0158b48aa407abe11b4c7f6356f07e4ad988b0b4bcefd9194b |
| INPUT.SL | x1pen/INPUT.SL | 8d751c3aca0534e31c23786adba8e5d71a3358cdb149e04e5928001f682ca18e |
| TILETEST.SL | tile/TILETEST.SL | 77c2fb6db9018826916655743dba7b6b0f1221e325167d96492a49fa9e0363fb |
| TILSPR.SL | tilespr/TILSPRTEST.SL | ee1689d5cadbb0436ab12e4d6eaab0159f713eb533d694467c6476dc27a36ded |
| CHIPTEST.SL | chip/CHIPTEST.SL | 6ab6ce48acfdb973e16475a27cdefc8c18d50c8149a4333c1c7d991489dd7945 |
| MAGICSMP.SL | MAGICSMPL.SL | a66536750f3a1263e7486ae7c16f8cf9be21db92d4ee8b4c6bb3960b9834c942 |
| MANDEL.SL | MANDEL.SL | 434ec380e1b22cae36deed9382d708ed6dbc50640955191204c3eadf408d43ab |
| FURUI.SL | FURUI.SL | a9347f6e56a63ada098ca103cf8aa231e180b41efc7a1c10b09eccbb84dfbec3 |
| SLCOPY.SL | slcopy.sl | ae3ad3aeb2ceb25ae6b8d26bb7bf6a05c263b77de39bf00367b20c677625a58b |
