# SLANG IDE の開発

SLANG IDE（ZX Spectrum Next の上で SLANG のプログラムを書き、コンパイルし、走らせ、NEX にする IDE）をビルドし、試験し、配布 zip を作るための覚え。使う人向けの説明は、リポジトリの最上位の `README.md`（`manual/README.md` から作る）。

- 版: `src/version.inc`（今は 0.1.0）。ライセンス: MIT（`LICENSE`、Copyright (c) 2026 OGINO Hiroshi）。
- 使う人の文書: `manual/`（`manual/README.md` から）。配布 zip の最上位に置く `CHANGES.md`・`THIRD_PARTY_NOTICES.md` の元は `dist/`。
- 開発の文書: `docs/`（配置は `docs/memory-map.md`、部品ごとの覚えは `docs/editor.md`・`docs/compiler.md` など）。

## できること

- エディタ（80 桁、64K まで、自動保存とセッションの記録、文字列の検索）
- コンパイラ（SLANG。PC の slangc の zxn と同じランタイム。`#ASM`、FLOAT、`#MODULE`、`#INCLUDE`、`#IF`）
- 走らせて IDE へ戻る（EXTEND R）、NEX の書き出し（EXTEND W）、`//#PAGE` のデータ、ファイラー（EXTEND L）
- 見本 15 本（`samples/`）

## 要るもの

- Python 3.9 以降（標準ライブラリだけ）。
- AILZ80ASM 1.0.31（https://github.com/AILight/AILZ80ASM 。`$AILZ80ASM`、`--assembler` か PATH で指す）。
- SLANG-compiler（https://github.com/h-o-soft/SLANG-compiler ）の取り出し。IDE のランタイムは、その `runtime/` から作る。今の版は main の 7a5c4a2。置き場を環境変数 `SLANG_HOME` で指す（無ければ、道具も試験も止まる）。

  ```sh
  git clone https://github.com/h-o-soft/SLANG-compiler
  git -C SLANG-compiler checkout 7a5c4a2
  export SLANG_HOME=$PWD/SLANG-compiler
  ```

- 試験には、さらに:
  - 同じ取り出しで組んだ slangc と slangbuild（.NET 8 の SDK で、`$SLANG_HOME` で `dotnet build -c Release`）。IDE の結果を比べる相手。`$SLANGC` で別の slangc も指せる。
  - C コンパイラ（`cc`。`CC` で変えられる）。試験の機械 `tests/machine.c` を組む。
- CSpect で見るときだけ: CSpect と NextZXOS のカードのイメージ（`docs/emulator-check.md`。置き場は `ZXN`）。

## 組み立て

```sh
AILZ80ASM=/path/to/AILZ80ASM SLANG_HOME=/path/to/SLANG-compiler python3 tools/build.py
```

- 出力: `build/sd/SLANGIDE/SLANGIDE.NEX`。部品ごとの大きさ: `build/sizes.json`。
- ランタイムは `$SLANG_HOME/runtime`。`--runtime` か `$SLANG_RUNTIME` で別の所も指せる（`docs/libpack.md`）。

## 試験

`tests/README.md` を参照。

## 配布 zip を作る

```sh
AILZ80ASM=/path/to/AILZ80ASM SLANG_HOME=/path/to/SLANG-compiler python3 tools/dist.py
```

- 出力: `build/dist/SLANGIDE-<版>.zip` と、SHA-256 の一覧 `build/dist/SLANGIDE-<版>.sha256`。
- コミットしていない変更があると止まる（試すときだけ `--allow-dirty`。名前に `-dirty` が付く）。
- 中身: 最上位に `README.md`・`README.en.md`（`manual/` の同じ名前のもののリンクに `manual/` を付けたもの）、`LICENSE.txt`、`THIRD_PARTY_NOTICES.md`、`LICENSE-SLANG.txt`・`LICENSE-APACHE-2.0.txt`（`dist/` の同じ名前のもの。SLANG-compiler の `LICENSE`・`LICENSE-APACHE-2.0.txt` をそのまま写したもので、ランタイムの元を替えたら写し直す。`tests/test_dist.py` が `$SLANG_HOME` のものと比べる）、`CHANGES.md`。`SLANGIDE/`（SD の `C:/SLANGIDE/` に写すもの: NEX、見本、見本が `//#PAGE` で読むデータ、`ARKOS.TXT`）。`manual/`（`.md` と `images/` の写真）。
- 欠けていると止まるもの: 見本が読むデータ、見本でも見本のデータでもないファイルが `samples/` にある、マニュアルのページやリンク切れ、どのページも使っていない写真、`dist/notices.txt` の表示のファイルとその名前（README と THIRD_PARTY_NOTICES）、Apache 2.0 の全文、版（`dist/CHANGES.md` の節、NEX の題）。

### 版を上げる・公開する

1. `src/version.inc` の `DB "n.n.n"` を書き替える（起動の画面の題と zip の名前が変わる）。
2. `dist/CHANGES.md` に `## n.n.n` の節を足す。
3. リポジトリの URL（https://github.com/h-o-soft/zxslang）は、`manual/README.md` と `manual/README.en.md` の「リポジトリ:」「Repository:」の行（それぞれ 1 か所）。変えたら `--readme` で最上位も作り直す。
4. コミットしてから `tools/dist.py`。zip は GitHub の Release に置く。
- 公開した後は、文書だけ直すときも版を上げる（同じ版の zip を中身違いで 2 つ出さない）。

### 最上位の README.md と README.en.md

- リポジトリの最上位の `README.md`・`README.en.md` は、`manual/README.md`・`manual/README.en.md` から作る（リンクに `manual/` を付けるだけ）。手で直さない。
- `manual/README.md` か `manual/README.en.md` を直したら `python3 tools/dist.py --readme` で作り直す。食い違っていると `tests/test_dist.py` が落ちる。
- 日本語と英語は一緒に直す。見出しの並び、表の行の数、コード、リンクと写真の行き先、`【URL 未定】` の数が違うと、`tools/dist.py` が止まる。ほかのマニュアルは、今は日本語だけ（英語の README にそう書いてある）。

## 移し入れたもの・権利

- 配布 zip に入るもの（SLANG のランタイム、z80float、字、見本のデータ、Arkos の再生部）は `dist/THIRD_PARTY_NOTICES.md`。
- 配布 zip に入らないもの:
  - `tests/vendor/`: superzazu/z80（Nicolas Allemand、MIT）。`tests/vendor/LICENSE` を参照。
  - `tools/font.py` と、`tests/machine.c` の元になったコードは、LSX-Dodgers Next（MIT）から写した。
  - 組み立てに使う AILZ80ASM は、リポジトリにも配布 zip にも入れない。

## マニュアルの書き方

`manual/` は、ZX Spectrum Next を知っている人が読む前提で書く。

- です・ます調。表の中の短い説明は「〜する」や体言止めでよい。
- よく使われているカタカナ語は、そのまま使う（アドレス、コメント、ローカル変数、マップ、コピーなど）。README にある言葉は README に合わせる（見本、走らせる、ファイルの一覧、メモリのページ、配布 zip）。
- Next の機能の固有の名前は原語で書く（Copper、Layer 2）。スプライト・タイルマップのような、ふつうに使うカタカナ語はそのまま。
- 表の見出しは「理由」「理由・対策」「内容」のように短い漢語にする（「わけ」「わけと、すること」「見せるもの」は使わない）。
- 見本の絵（`SPR.SPR` のパターン 0）は Positive Possum。「ポッサム」と書く。
- 言い換えの括弧は、読み手が知らない言葉にだけ付ける。Z80、NEX、ULA、MMU、NextReg、Layer 2 は説明しない。SLANG IDE だけの言葉は、初めて出るところで 1 回だけ説明する。
- 開発の話は書かない。PC 版との違いのような、使う人に要る話は書く。
- 書いてあることは、ソース・試験・CSpect で今の IDE と合っているかを確かめる。手順はその順に押して確かめる。
- 画面に出るメッセージは、そのまま `コード` で書く。
- `tests/test_manual.py` が、manual/ の全部のページ（`DONE` の一覧）に開発の言葉や前の言葉づかいが残っていないかを見る。ページを足したら `DONE` にも足す（足さないと試験が落ちる）。中のプログラムのうち、`MAIN()` があって `...` で省いていないものは、`tests/test_samples.py` がコンパイルする。

## スプライトの絵を PNG で直す

`tools/sprpng.py` で、`.SPR`（8 ビット、16 × 16、1 パターン 256 バイト）のパターンを PNG に書き出し、直した PNG を戻せる。

```sh
python3 tools/sprpng.py export samples/SPR.SPR 0 possum.png --scale 8
python3 tools/sprpng.py import samples/SPR.SPR 0 possum.png
```

- 色は Next のスプライトの既定のパレット（1 バイト RRRGGGBB）。透明の色 E3H は、PNG では alpha 0。
- 戻すときは、16 × 16 か、その整数倍（k × k の区画ごとに 1 色）の PNG。パレットに無い色、半透明、区画の中で色が混ざっている所があれば、何も書かずに止まる（近い色には寄せない）。
- `--snap [N]`（N は 1〜8。省くと 2）を付けると、どのチャンネルも N 以内でパレットの色に近い色を、その色として戻す。絵を描くソフトのカラープロファイルで、色が 1 ほどずれたときに使う。寄せた色と点の数を、1 色ずつ出す（`Snapped (181,109,0) -> (182,109,0) ACH: 68 dots`）。N より離れた色があれば、`--snap` を付けても止まる。パレットの段は 36 以上離れているので、どの色に寄せるかは迷わない。
