# 変わったこと

## 0.1.0

GitHub で公開した最初の版（https://github.com/h-o-soft/zxslang ）。IDE の動きは 0.0.1 と同じ。

- ソースを公開した（MIT）。組み立て方と試験の仕方は `docs/development.md`（日本語）。
- README に、リポジトリでのライセンスの置き場と、開発の文書への入口を足した。

## 0.0.1

最初の版（試しの版）。

- エディタ: 80 桁 × 24 行、テキストは 64K まで、自動保存とセッションの記録、文字列の検索、行への移動、色（行末・TAB の印、`[EOF]`、エラーのメッセージは赤）、押し続けたキーの繰り返し。
- コンパイラ: SLANG（PC の slangc の zxn と同じランタイム）、`#ASM`（Z80 / Z80N）、FLOAT、`#MODULE`、`#INCLUDE`、`#IF`、`CONST __NOROM`・`CONST __LOWRAM`。
- 走らせる（EXTEND R）と、その画面をもう一度見る（EXTEND V）、BREAK。
- NEX の書き出し（EXTEND W）。`//#PAGE` のデータのファイル。
- ファイラー（EXTEND L）。
- マニュアル（`manual/`）と見本 15 本。
